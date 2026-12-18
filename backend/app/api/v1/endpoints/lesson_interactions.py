import json
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status, BackgroundTasks
from sqlalchemy.orm import Session
from sqlalchemy import func
from datetime import datetime, timezone

from app.core.database import get_db
from app.models.user import User
from app.models.chat import ChatMessage
from app.models.course import (
    Course, UserCourse, Module, Lesson, LessonVideo,
    LessonProgress, LessonRating, LessonReport, LessonNote
)
from app.schemas.course import (
    LessonProgressUpdate, LessonProgressResponse, CourseProgressResponse,
    LessonRatingUpdate, LessonRatingResponse,
    LessonReportCreate, LessonReportUpdate, LessonReportResponse, LessonReportsCountResponse,
    PaginatedLessonReportsResponse,
    LessonNoteCreate, LessonNoteUpdate, LessonNoteResponse, PaginatedLessonNotesResponse
)
from app.api.v1.endpoints.users import get_current_user, require_admin_or_superadmin
from app.core.logger import logger
from app.services.webhook_service import check_and_dispatch_progress_events
from app.services.lesson_reports_service import list_paginated_lesson_reports

router = APIRouter(prefix="/courses", tags=["Interações e Progresso"])

def utc_now():
    return datetime.now(timezone.utc)

def verify_course_access(db: Session, user: User, course_id: int):
    """Verifica se o usuário tem permissão para acessar o curso."""
    if user.role in ["superadmin", "admin"]:
        return True
    if user.role == "aluno":
        access = db.query(UserCourse).filter(
            UserCourse.user_id == user.id,
            UserCourse.course_id == course_id
        ).first()
        if not access:
            raise HTTPException(status_code=403, detail="Você não possui acesso liberado a este curso.")
        return True
    raise HTTPException(status_code=403, detail="Acesso não autorizado aos cursos.")


# ============================================================================
# PROGRESSO DA AULA (MARCAR COMO ASSISTIDA / CONCLUÍDA)
# ============================================================================

def _parse_completed_video_ids(raw: Optional[str]) -> List[int]:
    """Converte o JSON salvo em `completed_video_ids_json` para lista segura de inteiros."""
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, list):
            return [int(x) for x in parsed if str(x).isdigit()]
    except Exception:
        pass
    return []


@router.get(
    "/{course_id}/progress",
    response_model=CourseProgressResponse,
    summary="Obter Progresso Geral do Curso",
    description="Retorna a lista de IDs de todas as aulas concluídas e o mapa de partes assistidas por aula."
)
def get_course_progress(
    course_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Retorna todas as aulas concluídas e as partes individuais concluídas neste curso."""
    verify_course_access(db, current_user, course_id)

    lesson_ids = [
        item[0] for item in db.query(Lesson.id)
        .join(Module, Lesson.module_id == Module.id)
        .filter(Module.course_id == course_id).all()
    ]

    if not lesson_ids:
        return CourseProgressResponse(course_id=course_id, completed_lesson_ids=[], lesson_parts_progress={})

    rows = db.query(LessonProgress).filter(
        LessonProgress.user_id == current_user.id,
        LessonProgress.lesson_id.in_(lesson_ids)
    ).all()

    completed_ids = [r.lesson_id for r in rows if r.is_completed]
    lesson_parts_progress = {}
    for r in rows:
        vid_ids = _parse_completed_video_ids(r.completed_video_ids_json)
        if vid_ids:
            lesson_parts_progress[r.lesson_id] = vid_ids

    return CourseProgressResponse(
        course_id=course_id,
        completed_lesson_ids=completed_ids,
        lesson_parts_progress=lesson_parts_progress
    )


@router.post(
    "/{course_id}/lessons/{lesson_id}/progress",
    response_model=LessonProgressResponse,
    summary="Marcar/Desmarcar Aula ou Parte Concluída",
    description="Alterna o status de conclusão da aula ou de uma parte específica (video_id). Dispara webhooks quando marcos de 25%, 50%, 75% ou 100% são alcançados."
)
def toggle_lesson_progress(
    course_id: int,
    lesson_id: int,
    background_tasks: BackgroundTasks,
    progress_in: Optional[LessonProgressUpdate] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Marca ou desmarca a aula (ou uma parte específica em aulas multi-partes) como assistida."""
    verify_course_access(db, current_user, course_id)

    lesson = db.query(Lesson).filter(Lesson.id == lesson_id).first()
    if not lesson:
        raise HTTPException(status_code=404, detail="Aula não encontrada.")

    record = db.query(LessonProgress).filter(
        LessonProgress.lesson_id == lesson_id,
        LessonProgress.user_id == current_user.id
    ).first()
    was_completed_before = bool(record and record.is_completed)

    all_lesson_videos = (
        db.query(LessonVideo)
        .filter(LessonVideo.lesson_id == lesson_id)
        .order_by(LessonVideo.order_index.asc(), LessonVideo.id.asc())
        .all()
    )

    video_id = progress_in.video_id if progress_in is not None else None
    target_video = next((v for v in all_lesson_videos if v.id == video_id), None) if video_id is not None else None

    if target_video is not None:
        target_lang = target_video.language or "pt"
        lang_videos = [v for v in all_lesson_videos if (v.language or "pt") == target_lang]
        valid_ids = [v.id for v in lang_videos]
        existing_ids = _parse_completed_video_ids(record.completed_video_ids_json) if record else []
        if was_completed_before and not existing_ids:
            existing_ids = list(valid_ids)

        part_target = progress_in.is_completed if progress_in is not None else (video_id not in existing_ids)
        if part_target and video_id not in existing_ids:
            existing_ids.append(video_id)
        elif not part_target and video_id in existing_ids:
            existing_ids = [vid for vid in existing_ids if vid != video_id]

        completed_in_lang = [vid for vid in existing_ids if vid in valid_ids]
        total_parts = len(valid_ids)
        target_status = bool(total_parts > 0 and len(completed_in_lang) >= total_parts)
        lesson_progress_pct = int(round((len(completed_in_lang) / total_parts) * 100)) if total_parts > 0 else (100 if target_status else 0)
        next_json_str = json.dumps(existing_ids)
    else:
        target_status = progress_in.is_completed if progress_in is not None else (not record.is_completed if record else True)
        all_ids = [v.id for v in all_lesson_videos]
        pt_videos = [v for v in all_lesson_videos if (v.language or "pt") == "pt"] or all_lesson_videos
        completed_in_lang = [v.id for v in pt_videos] if target_status else []
        total_parts = len(pt_videos)
        lesson_progress_pct = 100 if target_status else 0
        next_json_str = json.dumps(all_ids if target_status else [])

    # Coleta todas as lessons do curso para cálculo de marcos de progresso
    all_course_lesson_ids = [
        item[0] for item in db.query(Lesson.id)
        .join(Module, Lesson.module_id == Module.id)
        .filter(Module.course_id == course_id).all()
    ]
    total_course_lessons = len(all_course_lesson_ids)

    # Aulas concluídas antes
    completed_before_count = 0
    if total_course_lessons > 0:
        completed_before_count = db.query(LessonProgress).filter(
            LessonProgress.user_id == current_user.id,
            LessonProgress.lesson_id.in_(all_course_lesson_ids),
            LessonProgress.is_completed == True
        ).count()

    if record:
        record.is_completed = target_status
        record.completed_video_ids_json = next_json_str
        record.completed_at = utc_now() if target_status else None
        record.updated_at = utc_now()
    else:
        record = LessonProgress(
            lesson_id=lesson_id,
            user_id=current_user.id,
            is_completed=target_status,
            completed_video_ids_json=next_json_str,
            completed_at=utc_now() if target_status else None
        )
        db.add(record)

    db.commit()
    db.refresh(record)
    logger.info(
        f"Usuário {current_user.id} alterou progresso da aula {lesson_id} "
        f"(video_id={video_id}, concluida={target_status}, pct={lesson_progress_pct}%)"
    )

    # Gamificação: +15 pontos ao concluir aula (100%), +60 ao concluir módulo, +250 ao concluir curso
    xp_awarded = 0
    module_xp_awarded = 0
    course_xp_awarded = 0
    if target_status:
        try:
            from app.services.gamification_service import award_points
            pt = award_points(db, current_user, "lesson_completed", reference_id=lesson_id)
            if pt and getattr(pt, "is_new_award", False):
                xp_awarded = pt.points
            elif current_user.role in ["superadmin", "admin"]:
                xp_awarded = 15

            # Verifica se concluiu todas as aulas do módulo atual (+60 XP)
            if lesson.module_id:
                mod_lesson_ids = [
                    r[0] for r in db.query(Lesson.id).filter(Lesson.module_id == lesson.module_id).all()
                ]
                if mod_lesson_ids:
                    done_mod_count = db.query(LessonProgress).filter(
                        LessonProgress.user_id == current_user.id,
                        LessonProgress.lesson_id.in_(mod_lesson_ids),
                        LessonProgress.is_completed == True
                    ).count()
                    if done_mod_count >= len(mod_lesson_ids):
                        try:
                            from app.services.funnel_trigger_service import dispatch_lesson_module_funnels
                            dispatch_lesson_module_funnels(
                                db=db,
                                student_id=current_user.id,
                                course_id=course_id,
                                event_type="module",
                                module_id=lesson.module_id,
                            )
                        except Exception as f_err:
                            logger.error(f"Erro ao disparar funil de modulo concluido: {f_err}")
                        pt_mod = award_points(db, current_user, "module_completed", reference_id=lesson.module_id)
                        if pt_mod and getattr(pt_mod, "is_new_award", False):
                            module_xp_awarded = pt_mod.points
                        elif current_user.role in ["superadmin", "admin"]:
                            module_xp_awarded = 60

            # Verifica se concluiu todas as aulas do curso (+250 XP)
            if total_course_lessons > 0:
                done_course_count = db.query(LessonProgress).filter(
                    LessonProgress.user_id == current_user.id,
                    LessonProgress.lesson_id.in_(all_course_lesson_ids),
                    LessonProgress.is_completed == True
                ).count()
                if done_course_count >= total_course_lessons:
                    pt_course = award_points(db, current_user, "course_completed", reference_id=course_id)
                    if pt_course and getattr(pt_course, "is_new_award", False):
                        course_xp_awarded = pt_course.points
                    elif current_user.role in ["superadmin", "admin"]:
                        course_xp_awarded = 250
        except Exception as g_exc:
            logger.error(f"Erro ao atribuir pontos por aula/módulo/curso concluído: {g_exc}")
    else:
        if was_completed_before:
            try:
                from app.models.gamification import GamificationPoint
                db.query(GamificationPoint).filter(
                    GamificationPoint.user_id == current_user.id,
                    GamificationPoint.action == "lesson_completed",
                    GamificationPoint.reference_id == lesson_id
                ).delete(synchronize_session=False)
                if lesson.module_id:
                    db.query(GamificationPoint).filter(
                        GamificationPoint.user_id == current_user.id,
                        GamificationPoint.action == "module_completed",
                        GamificationPoint.reference_id == lesson.module_id
                    ).delete(synchronize_session=False)
                db.query(GamificationPoint).filter(
                    GamificationPoint.user_id == current_user.id,
                    GamificationPoint.action == "course_completed",
                    GamificationPoint.reference_id == course_id
                ).delete(synchronize_session=False)
                db.commit()
            except Exception as g_exc:
                logger.error(f"Erro ao remover pontos de aula desmarcada: {g_exc}")

    setattr(record, "completed_video_ids", completed_in_lang)
    setattr(record, "completed_parts_count", len(completed_in_lang))
    setattr(record, "total_parts_count", total_parts)
    setattr(record, "lesson_progress_pct", lesson_progress_pct)
    setattr(record, "xp_awarded", xp_awarded)
    setattr(record, "module_xp_awarded", module_xp_awarded)
    setattr(record, "course_xp_awarded", course_xp_awarded)

    # Se a aula foi marcada como assistida, verifica marcos (25%, 50%, 75%, 100%) e dispara webhooks
    if target_status and total_course_lessons > 0:
        completed_after_count = db.query(LessonProgress).filter(
            LessonProgress.user_id == current_user.id,
            LessonProgress.lesson_id.in_(all_course_lesson_ids),
            LessonProgress.is_completed == True
        ).count()

        previous_pct = int((completed_before_count / total_course_lessons) * 100)
        current_pct = int((completed_after_count / total_course_lessons) * 100)

        background_tasks.add_task(
            check_and_dispatch_progress_events,
            user_id=current_user.id,
            course_id=course_id,
            previous_percent=previous_pct,
            current_percent=current_pct,
            completed_lessons=completed_after_count,
            total_lessons=total_course_lessons,
            last_lesson_title=lesson.title or "",
            lesson_id=lesson_id,
        )

    return record


# ============================================================================
# AVALIAÇÃO DA AULA (0 A 5 ESTRELAS)
# ============================================================================

@router.get(
    "/{course_id}/lessons/{lesson_id}/rating",
    response_model=LessonRatingResponse,
    summary="Obter Avaliação da Aula",
    description="Retorna a nota dada pelo aluno logado, a média geral (1 a 5 estrelas) e o total de avaliações da aula."
)
def get_lesson_rating(
    course_id: int,
    lesson_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Retorna a avaliação do usuário atual e as estatísticas globais (média e total) da aula."""
    verify_course_access(db, current_user, course_id)

    lesson = db.query(Lesson).filter(Lesson.id == lesson_id).first()
    if not lesson:
        raise HTTPException(status_code=404, detail="Aula não encontrada.")

    # Avaliação do usuário atual
    user_rating_record = db.query(LessonRating).filter(
        LessonRating.lesson_id == lesson_id,
        LessonRating.user_id == current_user.id
    ).first()
    user_rating = user_rating_record.rating if user_rating_record else 0
    user_comment = user_rating_record.comment if user_rating_record else None

    # Estatísticas agregadas
    stats = db.query(
        func.avg(LessonRating.rating),
        func.count(LessonRating.id)
    ).filter(
        LessonRating.lesson_id == lesson_id,
        LessonRating.rating > 0
    ).first()

    avg_rating = round(float(stats[0]), 1) if stats and stats[0] is not None else 0.0
    total_ratings = int(stats[1]) if stats and stats[1] is not None else 0

    return LessonRatingResponse(
        lesson_id=lesson_id,
        user_rating=user_rating,
        user_comment=user_comment,
        average_rating=avg_rating,
        total_ratings=total_ratings
    )


@router.post(
    "/{course_id}/lessons/{lesson_id}/rating",
    response_model=LessonRatingResponse,
    summary="Avaliar Aula com Estrelas",
    description="Atribui nota de 1 a 5 estrelas para a aula pelo aluno logado (envie 0 para remover a nota)."
)
def rate_lesson(
    course_id: int,
    lesson_id: int,
    rating_in: LessonRatingUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Atribui ou atualiza a nota de 1 a 5 estrelas na aula (0 para remover avaliação)."""
    verify_course_access(db, current_user, course_id)

    if rating_in.rating < 0 or rating_in.rating > 5:
        raise HTTPException(status_code=400, detail="A avaliação deve ser entre 0 e 5 estrelas.")

    lesson = db.query(Lesson).filter(Lesson.id == lesson_id).first()
    if not lesson:
        raise HTTPException(status_code=404, detail="Aula não encontrada.")

    record = db.query(LessonRating).filter(
        LessonRating.lesson_id == lesson_id,
        LessonRating.user_id == current_user.id
    ).first()

    cleaned_comment = (rating_in.comment or "").strip() if rating_in.comment is not None else None
    if cleaned_comment == "":
        cleaned_comment = None

    if rating_in.rating == 0:
        if record:
            db.delete(record)
            db.commit()
        user_comment = None
    else:
        if record:
            record.rating = rating_in.rating
            if rating_in.comment is not None:
                record.comment = cleaned_comment
            record.updated_at = utc_now()
            user_comment = record.comment
        else:
            record = LessonRating(
                lesson_id=lesson_id,
                user_id=current_user.id,
                rating=rating_in.rating,
                comment=cleaned_comment,
            )
            db.add(record)
            user_comment = cleaned_comment
        db.commit()

    # Recalcula estatísticas
    stats = db.query(
        func.avg(LessonRating.rating),
        func.count(LessonRating.id)
    ).filter(
        LessonRating.lesson_id == lesson_id,
        LessonRating.rating > 0
    ).first()

    avg_rating = round(float(stats[0]), 1) if stats and stats[0] is not None else 0.0
    total_ratings = int(stats[1]) if stats and stats[1] is not None else 0

    return LessonRatingResponse(
        lesson_id=lesson_id,
        user_rating=rating_in.rating,
        user_comment=user_comment,
        average_rating=avg_rating,
        total_ratings=total_ratings
    )


@router.get(
    "/{course_id}/lessons/{lesson_id}/ratings",
    summary="Listar Quem Avaliou a Aula (Admin/Superadmin)",
    description="Lista paginada dos alunos que avaliaram a aula com suas respectivas notas e datas."
)
def list_lesson_ratings_detail(
    course_id: int,
    lesson_id: int,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    video_id: Optional[int] = Query(None, ge=1),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin),
):
    """Lista quem avaliou a aula (exige Admin ou Superadmin)."""
    import math
    query = (
        db.query(LessonRating, User)
        .join(User, User.id == LessonRating.user_id)
        .filter(LessonRating.lesson_id == lesson_id, LessonRating.rating > 0)
    )
    total = query.count()
    total_pages = max(1, math.ceil(total / limit))
    rows = (
        query.order_by(LessonRating.created_at.desc(), LessonRating.id.desc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )
    items = [
        {
            "id": r.id,
            "user_id": u.id,
            "user_name": u.name,
            "user_email": u.email,
            "user_avatar": u.avatar_url,
            "rating": r.rating,
            "comment": r.comment,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r, u in rows
    ]
    return {
        "items": items,
        "total": total,
        "page": page,
        "limit": limit,
        "total_pages": total_pages,
    }


# ============================================================================
# RELATO DE PROBLEMA NA AULA
# ============================================================================

@router.post(
    "/{course_id}/lessons/{lesson_id}/reports",
    response_model=LessonReportResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Denunciar/Reportar Problema na Aula",
    description="Permite ao aluno reportar problemas técnicos ou de conteúdo em uma aula (vídeo, áudio, material, conteúdo)."
)
def report_lesson_issue(
    course_id: int,
    lesson_id: int,
    report_in: LessonReportCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Envia um reporte de problema na aula (vídeo fora do ar, áudio com falha, material quebrado, etc)."""
    verify_course_access(db, current_user, course_id)

    from app.services.course_access import is_course_channel_locked_for_user
    s_locked, _, s_reason = is_course_channel_locked_for_user(db, current_user, course_id, "support")
    if s_locked:
        raise HTTPException(status_code=403, detail=s_reason or "O envio de relatos e suporte deste curso está temporariamente fechado.")

    if not report_in.description or not report_in.description.strip():
        raise HTTPException(status_code=400, detail="Por favor, descreva detalhadamente o problema encontrado.")

    lesson = db.query(Lesson).filter(Lesson.id == lesson_id).first()
    if not lesson:
        raise HTTPException(status_code=404, detail="Aula não encontrada.")

    new_report = LessonReport(
        lesson_id=lesson_id,
        user_id=current_user.id,
        issue_type=report_in.issue_type.strip(),
        description=report_in.description.strip(),
        status="open"
    )
    db.add(new_report)
    db.commit()
    db.refresh(new_report)

    logger.warning(
        f"Problema relatado na aula {lesson_id} pelo usuário {current_user.id} ({current_user.email}): "
        f"Tipo: {report_in.issue_type} - {report_in.description[:80]}"
    )

    return LessonReportResponse(
        id=new_report.id,
        lesson_id=new_report.lesson_id,
        user_id=new_report.user_id,
        issue_type=new_report.issue_type,
        description=new_report.description,
        status=new_report.status,
        created_at=new_report.created_at,
        user_name=current_user.name,
        user_role=current_user.role
    )


@router.get(
    "/reports/summary",
    response_model=LessonReportsCountResponse,
    summary="Resumo de Relatórios de Problemas",
    description="Retorna o consolidado de contadores de problemas reportados nas aulas (pendentes, resolvidos e total)."
)
def get_reports_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Retorna contadores de relatórios de aulas (pendentes, resolvidos e total)."""
    pending = db.query(func.count(LessonReport.id)).filter(LessonReport.status.in_(["open", "resolving"])).scalar() or 0
    resolved = db.query(func.count(LessonReport.id)).filter(LessonReport.status == "resolved").scalar() or 0
    total = db.query(func.count(LessonReport.id)).scalar() or 0
    return LessonReportsCountResponse(pending_count=pending, resolved_count=resolved, total_count=total)


@router.get(
    "/reports",
    response_model=PaginatedLessonReportsResponse,
    summary="Listar Problemas Reportados",
    description="Lista os relatórios de problemas técnicos ou de conteúdo enviados pelos alunos nas aulas com filtros e paginação no banco."
)
def list_reported_issues(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    status: Optional[str] = Query(None),
    issue_type: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Lista os problemas reportados nas aulas paginados no banco com filtros e contadores globais."""
    return list_paginated_lesson_reports(
        db=db,
        page=page,
        limit=limit,
        status_filter=status,
        issue_type=issue_type,
        search=search,
    )


@router.patch(
    "/reports/{report_id}",
    response_model=LessonReportResponse,
    summary="Atualizar Status do Relato de Problema",
    description="Atualiza o estado de resolução de um problema reportado ('open' para pendente, 'resolved' para resolvido). Exige perfil de Admin ou Superadmin."
)
def update_report_status(
    report_id: int,
    report_update: LessonReportUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin)
):
    """Atualiza o status de um reporte de problema ('open' ou 'resolved')."""
    rep = db.query(LessonReport).filter(LessonReport.id == report_id).first()
    if not rep:
        raise HTTPException(status_code=404, detail="Relato não encontrado.")

    new_status = report_update.status.strip().lower()
    if new_status not in ["open", "resolving", "resolved"]:
        raise HTTPException(status_code=400, detail="Status inválido. Use 'open', 'resolving' ou 'resolved'.")

    rep.status = new_status
    db.commit()
    db.refresh(rep)

    user_name = rep.user.name if rep.user else None
    user_email = rep.user.email if rep.user else None
    user_role = rep.user.role if rep.user else None
    lesson_title = rep.lesson.title if rep.lesson else None
    course_id = rep.lesson.module.course_id if (rep.lesson and rep.lesson.module) else None
    course_title = rep.lesson.module.course.title if (rep.lesson and rep.lesson.module and rep.lesson.module.course) else None
    module_id = rep.lesson.module_id if rep.lesson else None

    # Quando marcado como resolvido, notifica o aluno que abriu o chamado via DM
    if new_status == "resolved" and rep.user_id:
        try:
            lesson_name = lesson_title or f"Aula #{rep.lesson_id}"
            notification_text = (
                f"Olá, {user_name or 'Aluno'}! O relato que você enviou sobre a aula \"{lesson_name}\" "
                f"foi analisado e marcado como resolvido pela nossa equipe. Obrigado pelo seu feedback!"
            )
            button_url = f"internal://lesson/{course_id}/{rep.lesson_id}" if course_id else None
            dm_msg = ChatMessage(
                channel_type="dm",
                user_id=current_user.id,
                recipient_id=rep.user_id,
                message=notification_text,
                button_text="Acessar Aula",
                button_url=button_url,
                button_action_type="lesson"
            )
            db.add(dm_msg)
            db.commit()
            db.refresh(dm_msg)

            try:
                from app.api.v1.endpoints.chat import chat_manager
                chat_manager.send_to_user_sync(
                    rep.user_id,
                    "new_dm",
                    {
                        "sender_id": current_user.id,
                        "recipient_id": rep.user_id,
                        "message": {
                            "id": dm_msg.id,
                            "channel_type": "dm",
                            "message": dm_msg.message,
                            "user": {"id": current_user.id, "name": current_user.name, "role": current_user.role},
                            "recipient_id": rep.user_id,
                            "created_at": dm_msg.created_at.isoformat() if dm_msg.created_at else None,
                            "button_text": dm_msg.button_text,
                            "button_url": dm_msg.button_url,
                            "button_action_type": dm_msg.button_action_type,
                        }
                    }
                )
                chat_manager.send_to_user_sync(rep.user_id, "dm_updated", {"user_id": rep.user_id})
            except Exception as ws_err:
                logger.warning(f"Erro ao emitir evento de WebSocket para relato resolvido: {ws_err}")
        except Exception as dm_err:
            logger.error(f"Erro ao criar mensagem de notificação para relato resolvido: {dm_err}")

    logger.info(f"Relato {report_id} atualizado para status '{new_status}' por {current_user.email}")

    return LessonReportResponse(
        id=rep.id,
        lesson_id=rep.lesson_id,
        user_id=rep.user_id,
        issue_type=rep.issue_type,
        description=rep.description,
        status=rep.status,
        created_at=rep.created_at,
        user_name=user_name,
        user_email=user_email,
        user_role=user_role,
        lesson_title=lesson_title,
        course_id=course_id,
        course_title=course_title,
        module_id=module_id
    )


@router.delete(
    "/reports/{report_id}",
    summary="Excluir Relato de Problema",
    description="Remove definitivamente o registro de relato de problema de aula do banco de dados. Exige perfil de Admin ou Superadmin."
)
def delete_reported_issue(
    report_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin)
):
    """Exclui um registro de problema reportado."""
    rep = db.query(LessonReport).filter(LessonReport.id == report_id).first()
    if not rep:
        raise HTTPException(status_code=404, detail="Relato não encontrado.")

    db.delete(rep)
    db.commit()
    logger.info(f"Relato {report_id} excluído por {current_user.email}")
    return {"message": "Relato excluído com sucesso."}


# ============================================================================
# ANOTAÇÕES PESSOAIS DA AULA (LESSON NOTES) - PRIVADAS POR ALUNO
# ============================================================================

@router.get(
    "/{course_id}/lessons/{lesson_id}/notes",
    response_model=PaginatedLessonNotesResponse,
    summary="Listar Anotações Pessoais da Aula",
    description="Retorna as notas e apontamentos privados criados pelo aluno logado na respectiva aula com paginação no banco."
)
def list_lesson_notes(
    course_id: int,
    lesson_id: int,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    video_id: Optional[int] = Query(None, ge=1),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Lista as anotações privadas paginadas do usuário para a aula especificada."""
    verify_course_access(db, current_user, course_id)

    lesson = db.query(Lesson).filter(Lesson.id == lesson_id).first()
    if not lesson:
        raise HTTPException(status_code=404, detail="Aula não encontrada.")

    base_query = db.query(LessonNote).filter(
        LessonNote.lesson_id == lesson_id,
        LessonNote.user_id == current_user.id
    )
    if video_id is not None:
        base_query = base_query.filter(LessonNote.video_id == video_id)
    total = base_query.count()
    total_pages = max(1, (total + limit - 1) // limit)
    notes = (
        base_query.order_by(LessonNote.created_at.desc(), LessonNote.id.desc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )

    return PaginatedLessonNotesResponse(
        items=notes,
        total=total,
        page=page,
        limit=limit,
        total_pages=total_pages,
    )


@router.post(
    "/{course_id}/lessons/{lesson_id}/notes",
    response_model=LessonNoteResponse,
    summary="Criar Anotação Pessoal na Aula",
    description="Cria uma nova anotação/bloco de notas pessoal associada à aula e visível apenas para o próprio aluno."
)
def create_lesson_note(
    course_id: int,
    lesson_id: int,
    note_in: LessonNoteCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Cria uma nova anotação privada (badge/card) para a aula."""
    verify_course_access(db, current_user, course_id)

    if not note_in.content.strip():
        raise HTTPException(status_code=400, detail="O conteúdo da anotação não pode estar vazio.")

    lesson = db.query(Lesson).filter(Lesson.id == lesson_id).first()
    if not lesson:
        raise HTTPException(status_code=404, detail="Aula não encontrada.")

    note = LessonNote(
        lesson_id=lesson_id,
        video_id=note_in.video_id,
        user_id=current_user.id,
        content=note_in.content.strip()
    )
    db.add(note)
    db.commit()
    db.refresh(note)
    logger.info(f"Usuário {current_user.id} ({current_user.email}) criou anotação {note.id} na aula {lesson_id}")
    return note


@router.put(
    "/{course_id}/lessons/{lesson_id}/notes/{note_id}",
    response_model=LessonNoteResponse,
    summary="Atualizar Anotação Pessoal da Aula",
    description="Atualiza o texto de uma anotação pessoal existente do aluno logado."
)
def update_lesson_note(
    course_id: int,
    lesson_id: int,
    note_id: int,
    note_in: LessonNoteUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Atualiza uma anotação privada existente."""
    verify_course_access(db, current_user, course_id)

    if not note_in.content.strip():
        raise HTTPException(status_code=400, detail="O conteúdo da anotação não pode estar vazio.")

    note = db.query(LessonNote).filter(
        LessonNote.id == note_id,
        LessonNote.lesson_id == lesson_id,
        LessonNote.user_id == current_user.id
    ).first()

    if not note:
        raise HTTPException(status_code=404, detail="Anotação não encontrada ou sem permissão.")

    note.content = note_in.content.strip()
    note.updated_at = utc_now()
    db.commit()
    db.refresh(note)
    logger.info(f"Usuário {current_user.id} atualizou anotação {note_id} na aula {lesson_id}")
    return note


@router.delete(
    "/{course_id}/lessons/{lesson_id}/notes/{note_id}",
    summary="Excluir Anotação Pessoal da Aula",
    description="Remove definitivamente uma anotação pessoal de aula pertencente ao aluno logado."
)
def delete_lesson_note(
    course_id: int,
    lesson_id: int,
    note_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Exclui uma anotação privada do aluno."""
    verify_course_access(db, current_user, course_id)

    note = db.query(LessonNote).filter(
        LessonNote.id == note_id,
        LessonNote.lesson_id == lesson_id,
        LessonNote.user_id == current_user.id
    ).first()

    if not note:
        raise HTTPException(status_code=404, detail="Anotação não encontrada ou sem permissão.")

    db.delete(note)
    db.commit()
    logger.info(f"Usuário {current_user.id} excluiu anotação {note_id} na aula {lesson_id}")
    return {"message": "Anotação excluída com sucesso."}


# ============================================================================
# CONTEXTO DE AULA PARA MENÇÕES E LINKS (CURSO + MÓDULO + AULA)
# ============================================================================

@router.get(
    "/lessons/{lesson_id}/context",
    summary="Obter Contexto de Curso e Módulo da Aula para Menções",
    description="Retorna título do curso, módulo e aula para exibição enriquecida nas menções do chat."
)
def get_lesson_mention_context(
    lesson_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Retorna metadados de identificação pública da aula para exibição em links do chat."""
    lesson = db.query(Lesson).filter(Lesson.id == lesson_id).first()
    if not lesson:
        raise HTTPException(status_code=404, detail="Aula não encontrada.")

    module = db.query(Module).filter(Module.id == lesson.module_id).first()
    course = db.query(Course).filter(Course.id == module.course_id).first() if module else None

    return {
        "lesson_id": lesson.id,
        "lesson_title": lesson.title,
        "module_id": module.id if module else None,
        "module_title": module.title if module else None,
        "course_id": course.id if course else None,
        "course_title": course.title if course else None,
    }



