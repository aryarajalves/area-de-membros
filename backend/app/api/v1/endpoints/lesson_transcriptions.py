import json
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks, Query, Header
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.logger import logger
from app.models.user import User
from app.models.course import Course, Module, Lesson, LessonVideo, LessonTranscription, UserCourse, utc_now
from app.schemas.course import (
    LessonTranscriptionResponse,
    LessonTranscriptionTriggerRequest,
    LessonTranscriptionTranslateRequest,
    LessonMetadataGenerateRequest,
    LessonChaptersUpdateRequest,
    LessonChapter,
    LessonVideoResponse,
)
from app.services.ai_multipart_transcription_service import (
    run_multipart_transcription_background_task,
    translate_lesson_transcription,
    _parse_duration_str_to_seconds,
    _get_main_language_parts,
)
from app.services.ai_transcription_service import format_cost_brl
from app.api.v1.endpoints.users import get_current_user, require_admin_or_superadmin
from app.api.v1.endpoints.courses import _verify_student_course_access
from app.services.ai_transcription_service import (
    ai_transcription_service,
    run_transcription_background_task,
    get_or_calculate_transcription_cost
)

router = APIRouter(prefix="/courses", tags=["Lesson Transcriptions"])


def get_current_user_from_header_or_query(
    authorization: Optional[str] = Header(None),
    x_api_key: Optional[str] = Header(None),
    token: Optional[str] = Query(None),
    db: Session = Depends(get_db)
) -> User:
    """
    Permite autenticação via Header Authorization/X-Api-Key ou via Query Parameter 'token'.
    Isso é essencial para abertura direta de documentos HTML em novas abas do navegador (window.open).
    """
    auth_header = authorization
    if not auth_header and token:
        auth_header = f"Bearer {token.strip()}"
    return get_current_user(authorization=auth_header, x_api_key=x_api_key, db=db)


def _check_lesson_access(db: Session, course_id: int, module_id: int, lesson_id: int, user: User) -> Lesson:
    """Valida se a aula pertence ao curso/módulo e se o usuário tem permissão para acessá-la."""
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Curso não encontrado.")

    module = db.query(Module).filter(Module.id == module_id, Module.course_id == course_id).first()
    if not module:
        raise HTTPException(status_code=404, detail="Módulo não encontrado.")

    lesson = db.query(Lesson).filter(Lesson.id == lesson_id, Lesson.module_id == module_id).first()
    if not lesson:
        raise HTTPException(status_code=404, detail="Aula não encontrada.")

    # Se não for gestor/admin, valida se o aluno tem acesso liberado ao curso
    if user.role not in ["admin", "superadmin"]:
        _verify_student_course_access(db, user.id, course_id)

    return lesson


def _normalize_legacy_part_chapters(raw_chapters_str: Optional[str], parts: List[LessonVideo], target_idx: int) -> list:
    """Para aulas antigas cujo resumo foi gerado combinando partes, isola e normaliza a minutagem (00:00..fim da parte)."""
    try:
        chapters = json.loads(raw_chapters_str or "[]") if isinstance(raw_chapters_str, str) else (raw_chapters_str or [])
    except Exception:
        return []
    if not isinstance(chapters, list) or not chapters:
        return []

    target_vid = parts[target_idx]
    target_dur = _parse_duration_str_to_seconds(target_vid.duration)
    offset_before = sum(_parse_duration_str_to_seconds(parts[i].duration) for i in range(target_idx))

    if target_idx == 0:
        if target_dur <= 0:
            return chapters
        return [c for c in chapters if isinstance(c, dict) and float(c.get("seconds") or 0) <= target_dur + 5]

    if offset_before <= 0:
        return [c for c in chapters if isinstance(c, dict) and (target_dur <= 0 or float(c.get("seconds") or 0) <= target_dur)]

    part_chapters = []
    for c in chapters:
        if not isinstance(c, dict):
            continue
        sec = float(c.get("seconds") or 0)
        if sec + 30 >= offset_before:
            rel_sec = max(0.0, sec - offset_before)
            if target_dur > 0 and rel_sec > target_dur + 5:
                continue
            m, s = divmod(int(round(rel_sec)), 60)
            h, m = divmod(m, 60)
            t_str = f"{h:02d}:{m:02d}:{s:02d}" if h > 0 else f"{m:02d}:{s:02d}"
            part_chapters.append({"time": t_str, "seconds": rel_sec, "title": c.get("title", ""), "part_index": target_idx})

    if part_chapters and part_chapters[0]["seconds"] > 0:
        part_chapters[0]["seconds"] = 0.0
        part_chapters[0]["time"] = "00:00"
    return part_chapters


@router.get(
    "/{course_id}/modules/{module_id}/lessons/{lesson_id}/transcription",
    response_model=LessonTranscriptionResponse
)
def get_lesson_transcription(
    course_id: int,
    module_id: int,
    lesson_id: int,
    lang: Optional[str] = Query("pt"),
    video_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Retorna a transcrição e resumo inteligente gerados para a aula ou para a parte selecionada (video_id)."""
    lesson = _check_lesson_access(db, course_id, module_id, lesson_id, current_user)

    transcription = db.query(LessonTranscription).filter(
        LessonTranscription.lesson_id == lesson_id
    ).first()

    parts = _get_main_language_parts(lesson)
    is_multipart = len(parts) > 1
    target_vid: Optional[LessonVideo] = None
    target_idx = 0
    if video_id is not None and lesson.videos:
        for idx, v in enumerate(parts or lesson.videos):
            if v.id == video_id:
                target_vid = v
                target_idx = idx
                break
    elif is_multipart and parts:
        target_vid = parts[0]
        target_idx = 0

    from app.services.audio_chunker import get_transcription_progress
    if transcription and transcription.status == "processing":
        prog = get_transcription_progress(lesson_id)
        return LessonTranscriptionResponse(
            id=transcription.id,
            lesson_id=lesson_id,
            lesson_title=(target_vid.title if target_vid and target_vid.title else lesson.title),
            lesson_description=(target_vid.description if target_vid else lesson.description),
            full_transcript="",
            summary_html="",
            summary_markdown="",
            key_takeaways=[],
            chapters=[],
            status="processing",
            error_message=None,
            progress_percent=prog.get("progress_percent"),
            progress_step=prog.get("progress_step"),
            estimated_remaining_seconds=prog.get("estimated_remaining_seconds"),
            created_at=transcription.created_at,
            updated_at=transcription.updated_at,
        )

    # Se for aula com múltiplas partes e a parte selecionada ainda não foi transcrita, retorna not_started para ela
    if is_multipart and target_vid and not target_vid.is_transcribed:
        return LessonTranscriptionResponse(
            id=transcription.id if transcription else 0,
            lesson_id=lesson_id,
            lesson_title=target_vid.title or lesson.title,
            lesson_description=target_vid.description if target_idx > 0 else (target_vid.description or lesson.description),
            full_transcript="",
            summary_html="",
            summary_markdown="",
            key_takeaways=[],
            chapters=[],
            status="not_started",
            error_message=None,
        )

    if not transcription:
        return LessonTranscriptionResponse(
            id=0,
            lesson_id=lesson_id,
            lesson_title=lesson.title,
            lesson_description=lesson.description,
            full_transcript="",
            summary_html="",
            summary_markdown="",
            key_takeaways=[],
            chapters=[],
            status="not_started",
            error_message=None,
        )

    is_admin = current_user.role in ["admin", "superadmin"]
    req_lang = (lang or "pt").strip().lower()

    # Se a parte selecionada possui seu próprio resumo e capítulos isolados em summary_data_json
    if target_vid and target_vid.summary_data_json:
        try:
            p_data = json.loads(target_vid.summary_data_json)
        except Exception:
            p_data = {}
        if p_data:
            p_trans = p_data.get("translations") or {}
            active_p = p_trans.get(req_lang) if req_lang != "pt" else None
            active_lang_resp = req_lang if active_p else "pt"
            p_cost_brl = p_data.get("estimated_cost_brl")
            return LessonTranscriptionResponse(
                id=transcription.id,
                lesson_id=transcription.lesson_id,
                lesson_title=target_vid.title or lesson.title,
                lesson_description=target_vid.description if target_idx > 0 else (target_vid.description or lesson.description),
                full_transcript=(target_vid.transcript_text or "") if is_admin else "",
                summary_html=active_p.get("summary_html") if active_p else p_data.get("summary_html"),
                summary_markdown=active_p.get("summary_markdown") if active_p else p_data.get("summary_markdown"),
                key_takeaways=active_p.get("key_takeaways") if active_p else p_data.get("key_takeaways"),
                chapters=active_p.get("chapters") if active_p else p_data.get("chapters"),
                active_language=active_lang_resp,
                available_translations=list(p_trans.keys()),
                status="completed",
                error_message=None,
                audio_duration_seconds=p_data.get("audio_duration_seconds") if is_admin else None,
                prompt_tokens=p_data.get("prompt_tokens") if is_admin else None,
                completion_tokens=p_data.get("completion_tokens") if is_admin else None,
                estimated_cost_usd=p_data.get("estimated_cost_usd") if is_admin else None,
                estimated_cost_brl=p_cost_brl if is_admin else None,
                estimated_cost_formatted=format_cost_brl(p_cost_brl) if (is_admin and p_cost_brl is not None) else None,
                agentflow_kb_id=transcription.agentflow_kb_id,
                agentflow_synced_at=transcription.agentflow_synced_at,
                created_at=transcription.created_at,
                updated_at=transcription.updated_at,
            )

    # Evita exibir capítulos/resumo da Parte 1 quando o aluno selecionou Parte 2, 3... sem resumo próprio
    if target_vid and target_idx > 0:
        return LessonTranscriptionResponse(
            id=0,
            lesson_id=lesson_id,
            lesson_title=target_vid.title or lesson.title,
            lesson_description=target_vid.description or "",
            full_transcript=(target_vid.transcript_text or "") if is_admin else "",
            summary_html="",
            summary_markdown="",
            key_takeaways=[],
            chapters=[],
            status="completed" if target_vid.is_transcribed else "not_started",
            error_message=None,
        )

    cost_info = get_or_calculate_transcription_cost(transcription, lesson) if is_admin else {}

    if is_admin and transcription.status == "completed" and transcription.estimated_cost_brl is None and cost_info.get("estimated_cost_brl") is not None:
        try:
            transcription.audio_duration_seconds = cost_info.get("audio_duration_seconds")
            transcription.prompt_tokens = cost_info.get("prompt_tokens")
            transcription.completion_tokens = cost_info.get("completion_tokens")
            transcription.estimated_cost_usd = cost_info.get("estimated_cost_usd")
            transcription.estimated_cost_brl = cost_info.get("estimated_cost_brl")
            db.commit()
            db.refresh(transcription)
        except Exception:
            db.rollback()

    translations_dict = {}
    if transcription.translations_json:
        try:
            translations_dict = json.loads(transcription.translations_json)
        except Exception:
            translations_dict = {}

    active_data = translations_dict.get(req_lang) if req_lang != "pt" else None
    active_lang_resp = req_lang if active_data else "pt"

    raw_chapters_out = active_data.get("chapters") if active_data else transcription.chapters
    if is_multipart and target_vid:
        chapters_out = _normalize_legacy_part_chapters(raw_chapters_out, parts, target_idx)
        transcript_out = (target_vid.transcript_text or "") if is_admin else ""
    else:
        chapters_out = raw_chapters_out
        transcript_out = (transcription.full_transcript or "") if is_admin else ""

    return LessonTranscriptionResponse(
        id=transcription.id,
        lesson_id=transcription.lesson_id,
        lesson_title=(target_vid.title if target_vid and target_vid.title else lesson.title),
        lesson_description=(target_vid.description if (target_vid and target_idx > 0) else lesson.description),
        full_transcript=transcript_out,
        summary_html=active_data.get("summary_html") if active_data else transcription.summary_html,
        summary_markdown=active_data.get("summary_markdown") if active_data else transcription.summary_markdown,
        key_takeaways=active_data.get("key_takeaways") if active_data else transcription.key_takeaways,
        chapters=chapters_out,
        active_language=active_lang_resp,
        available_translations=list(translations_dict.keys()),
        status=transcription.status or "ready",
        error_message=transcription.error_message,
        audio_duration_seconds=cost_info.get("audio_duration_seconds") if is_admin else None,
        prompt_tokens=cost_info.get("prompt_tokens") if is_admin else None,
        completion_tokens=cost_info.get("completion_tokens") if is_admin else None,
        estimated_cost_usd=cost_info.get("estimated_cost_usd") if is_admin else None,
        estimated_cost_brl=cost_info.get("estimated_cost_brl") if is_admin else None,
        estimated_cost_formatted=cost_info.get("estimated_cost_formatted") if is_admin else None,
        agentflow_kb_id=transcription.agentflow_kb_id,
        agentflow_synced_at=transcription.agentflow_synced_at,
        created_at=transcription.created_at,
        updated_at=transcription.updated_at,
    )


from app.services.ai_transcription_service import ai_transcription_service, run_transcription_background_task


@router.post(
    "/{course_id}/modules/{module_id}/lessons/{lesson_id}/transcribe",
    response_model=LessonTranscriptionResponse
)
def trigger_lesson_transcription(
    course_id: int,
    module_id: int,
    lesson_id: int,
    background_tasks: BackgroundTasks,
    payload: LessonTranscriptionTriggerRequest = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin)
):
    """
    Dispara a transcrição do vídeo da aula com a API Whisper da OpenAI
    e gera o documento HTML de resumo inteligente com GPT-4o em background task.
    Restrito a administradores e instrutores para gestão de custos de API.
    """
    lesson = _check_lesson_access(db, course_id, module_id, lesson_id, current_user)

    # Identifica fonte de vídeo
    video_url = payload.video_url if payload and payload.video_url else None
    if not video_url:
        first_video = db.query(LessonVideo).filter(LessonVideo.lesson_id == lesson_id).order_by(LessonVideo.id.asc()).first()
        if first_video:
            video_url = first_video.video_url

    if not video_url:
        raise HTTPException(
            status_code=400,
            detail="Nenhum vídeo foi encontrado para esta aula. Adicione um vídeo antes de gerar a transcrição."
        )

    # Inicializa ou atualiza registro no banco com status 'processing'
    transcription = db.query(LessonTranscription).filter(
        LessonTranscription.lesson_id == lesson_id
    ).first()

    if not transcription:
        transcription = LessonTranscription(
            lesson_id=lesson_id,
            full_transcript="",
            status="processing",
            generated_by_user_id=current_user.id
        )
        db.add(transcription)
    else:
        transcription.status = "processing"
        transcription.error_message = None
        transcription.generated_by_user_id = current_user.id

    db.commit()
    db.refresh(transcription)

    target_video_id = payload.video_id if payload and payload.video_id else None
    logger.info(
        f"Enfileirando tarefa de transcrição (video_id={target_video_id}) para aula {lesson_id} por {current_user.email}"
    )
    background_tasks.add_task(
        run_multipart_transcription_background_task,
        lesson_id=lesson_id,
        user_id=current_user.id,
        force_retranscribe=bool(payload.force_retranscribe) if payload else False,
        target_video_id=target_video_id,
    )

    return transcription


@router.post(
    "/{course_id}/modules/{module_id}/lessons/{lesson_id}/transcription/translate",
    summary="Traduzir textos da transcrição (Resumo, Capítulos, Destaques) para outro idioma"
)
async def translate_transcription_endpoint(
    course_id: int,
    module_id: int,
    lesson_id: int,
    payload: LessonTranscriptionTranslateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Traduz sob demanda (com cache persistente) os textos gerados por IA para o idioma escolhido."""
    _check_lesson_access(db, course_id, module_id, lesson_id, current_user)
    translated = await translate_lesson_transcription(
        db=db,
        lesson_id=lesson_id,
        target_language=payload.target_language,
        target_language_label=payload.target_language_label,
        force_retranslate=bool(payload.force_retranslate)
    )
    return {"status": "ok", "target_language": payload.target_language, "data": translated}


@router.get(
    "/{course_id}/modules/{module_id}/lessons/{lesson_id}/transcription/html",
    response_class=HTMLResponse
)
def get_lesson_transcription_html(
    course_id: int,
    module_id: int,
    lesson_id: int,
    token: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_header_or_query)
):
    """
    Retorna o documento HTML5 inteligente gerado por IA para visualização e impressão direta.
    """
    lesson = _check_lesson_access(db, course_id, module_id, lesson_id, current_user)

    transcription = db.query(LessonTranscription).filter(
        LessonTranscription.lesson_id == lesson_id
    ).first()

    if not transcription or not transcription.summary_html:
        raise HTTPException(
            status_code=404,
            detail="O documento de resumo inteligente ainda não foi gerado para esta aula."
        )

    return HTMLResponse(
        content=transcription.summary_html,
        status_code=200,
        media_type="text/html; charset=utf-8",
        headers={
            "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; img-src https: data:; sandbox",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
        },
    )


@router.delete(
    "/{course_id}/modules/{module_id}/lessons/{lesson_id}/transcription",
    status_code=status.HTTP_200_OK
)
def reset_lesson_transcription(
    course_id: int,
    module_id: int,
    lesson_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin)
):
    """
    Cancela ou redefine o registro de transcrição da aula, permitindo reiniciar o processo caso fique travado.
    """
    _check_lesson_access(db, course_id, module_id, lesson_id, current_user)

    transcription = db.query(LessonTranscription).filter(
        LessonTranscription.lesson_id == lesson_id
    ).first()

    if transcription:
        transcription.status = "not_started"
        transcription.error_message = None
        db.commit()

    return {"message": "Status de transcrição resetado com sucesso."}


@router.post(
    "/{course_id}/modules/{module_id}/lessons/{lesson_id}/generate-metadata"
)
async def generate_lesson_title_and_description(
    course_id: int,
    module_id: int,
    lesson_id: int,
    payload: Optional[LessonMetadataGenerateRequest] = None,
    video_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin)
):
    """
    Gera título e descrição com IA a partir da transcrição existente.
    Se video_id apontar para uma parte específica (ex: Parte 2), gera e salva
    apenas o título e a descrição daquela parte, sem alterar as demais partes.
    """
    lesson = _check_lesson_access(db, course_id, module_id, lesson_id, current_user)

    transcription = db.query(LessonTranscription).filter(
        LessonTranscription.lesson_id == lesson_id
    ).first()

    eff_video_id = (payload.video_id if payload and payload.video_id else None) or video_id
    parts = _get_main_language_parts(lesson)
    is_multipart = len(parts) > 1
    target_vid: Optional[LessonVideo] = None
    target_idx = 0
    if eff_video_id is not None and lesson.videos:
        for idx, v in enumerate(parts or lesson.videos):
            if v.id == eff_video_id:
                target_vid = v
                target_idx = idx
                break
    elif is_multipart and parts:
        target_vid = parts[0]
        target_idx = 0

    if is_multipart and target_vid:
        part_transcript = (target_vid.transcript_text or "").strip()
        if len(part_transcript) < 10:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"A Parte {target_idx + 1} ainda não possui transcrição concluída. Gere a transcrição desta parte primeiro."
            )
        result = await ai_transcription_service.generate_lesson_title_and_description(
            transcript=part_transcript,
            current_title=target_vid.title or f"{lesson.title} - Parte {target_idx + 1}"
        )
        target_vid.title = result["title"]
        target_vid.description = result["description"]
        if target_idx == 0:
            lesson.title = result["title"]
            lesson.description = result["description"]
    else:
        if not transcription or not transcription.full_transcript or len(transcription.full_transcript.strip()) < 10:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A aula ainda não possui uma transcrição concluída. Gere a transcrição primeiro antes de criar o título e a descrição."
            )
        result = await ai_transcription_service.generate_lesson_title_and_description(
            transcript=transcription.full_transcript,
            current_title=lesson.title
        )
        lesson.title = result["title"]
        lesson.description = result["description"]
        for v in lesson.videos:
            if (v.order_index or 0) == 0 and (v.language == "pt" or len(lesson.videos) == 1):
                v.title = lesson.title
                v.description = lesson.description

    db.commit()
    db.refresh(lesson)

    logger.info(
        f"[AI Metadata] Título e descrição gerados para aula {lesson_id} (video_id={eff_video_id}): '{result['title']}'"
    )

    return {
        "id": lesson.id,
        "title": lesson.title,
        "description": lesson.description,
        "duration": lesson.duration,
        "module_id": lesson.module_id,
        "target_video_id": target_vid.id if target_vid else None,
        "generated_title": result["title"],
        "generated_description": result["description"],
        "videos": [LessonVideoResponse.model_validate(v).model_dump() for v in lesson.videos],
    }


def parse_chapter_time_to_seconds(time_str: str) -> float:
    """Converte string MM:SS ou HH:MM:SS para segundos em ponto flutuante."""
    parts = str(time_str).strip().split(":")
    try:
        if len(parts) == 3:
            return float(int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2]))
        elif len(parts) == 2:
            return float(int(parts[0]) * 60 + float(parts[1]))
    except Exception:
        pass
    return 0.0


def format_seconds_to_chapter_time(seconds: float) -> str:
    """Formata segundos para string de minutagem MM:SS ou HH:MM:SS."""
    s = int(round(seconds))
    hrs = s // 3600
    mins = (s % 3600) // 60
    secs = s % 60
    if hrs > 0:
        return f"{hrs:02d}:{mins:02d}:{secs:02d}"
    return f"{mins:02d}:{secs:02d}"


@router.put(
    "/{course_id}/modules/{module_id}/lessons/{lesson_id}/transcription/chapters",
    response_model=LessonTranscriptionResponse
)
def update_lesson_chapters(
    course_id: int,
    module_id: int,
    lesson_id: int,
    payload: LessonChaptersUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin)
):
    """
    Atualiza os capítulos e minutagens da aula gerados por IA.
    Permite aos administradores corrigir palavras grafadas incorretamente, ajustar minutagens ou adicionar/remover capítulos.
    Acesso restrito a Administradores e Super Admins.
    """
    lesson = _check_lesson_access(db, course_id, module_id, lesson_id, current_user)

    transcription = db.query(LessonTranscription).filter(
        LessonTranscription.lesson_id == lesson_id
    ).first()

    if not transcription:
        transcription = LessonTranscription(
            lesson_id=lesson_id,
            full_transcript="",
            status="ready",
            generated_by_user_id=current_user.id
        )
        db.add(transcription)

    clean_chapters = []
    for item in payload.chapters:
        title = (item.title or "").strip()
        if not title:
            continue
        time_str = (item.time or "00:00").strip()
        sec = item.seconds
        if sec is None or sec <= 0:
            sec = parse_chapter_time_to_seconds(time_str)
        if not time_str or (time_str == "00:00" and sec > 0):
            time_str = format_seconds_to_chapter_time(sec)

        clean_chapters.append({
            "time": time_str,
            "seconds": float(sec),
            "title": title
        })

    # Ordena por minutagem (seconds) crescente
    clean_chapters.sort(key=lambda x: x["seconds"])

    if payload.video_id and lesson.videos:
        target_vid = next((v for v in lesson.videos if v.id == payload.video_id), None)
        if target_vid and target_vid.summary_data_json:
            try:
                p_data = json.loads(target_vid.summary_data_json)
                p_data["chapters"] = clean_chapters
                target_vid.summary_data_json = json.dumps(p_data, ensure_ascii=False)
            except Exception:
                pass

    transcription.chapters = json.dumps(clean_chapters, ensure_ascii=False)
    transcription.updated_at = utc_now()
    db.commit()
    db.refresh(transcription)

    logger.info(
        f"[Chapters] Capítulos da aula {lesson_id} atualizados com sucesso por {current_user.email} (total: {len(clean_chapters)})"
    )

    is_admin = current_user.role in ["admin", "superadmin"]
    cost_info = get_or_calculate_transcription_cost(transcription, lesson) if is_admin else {}

    return LessonTranscriptionResponse(
        id=transcription.id,
        lesson_id=transcription.lesson_id,
        lesson_title=lesson.title,
        lesson_description=lesson.description,
        full_transcript=(transcription.full_transcript or "") if is_admin else "",
        summary_html=transcription.summary_html,
        summary_markdown=transcription.summary_markdown,
        key_takeaways=transcription.key_takeaways,
        chapters=clean_chapters,
        status=transcription.status or "ready",
        error_message=transcription.error_message,
        audio_duration_seconds=cost_info.get("audio_duration_seconds") if is_admin else None,
        prompt_tokens=cost_info.get("prompt_tokens") if is_admin else None,
        completion_tokens=cost_info.get("completion_tokens") if is_admin else None,
        estimated_cost_usd=cost_info.get("estimated_cost_usd") if is_admin else None,
        estimated_cost_brl=cost_info.get("estimated_cost_brl") if is_admin else None,
        estimated_cost_formatted=cost_info.get("estimated_cost_formatted") if is_admin else None,
        agentflow_kb_id=transcription.agentflow_kb_id,
        agentflow_synced_at=transcription.agentflow_synced_at,
        created_at=transcription.created_at,
        updated_at=transcription.updated_at
    )


