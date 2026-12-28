import os
import json
import uuid
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.core.database import get_db
from app.core.logger import logger
from app.models.user import User
from app.models.course import Course, UserCourse, Module, Lesson, LessonVideo, LessonComment, LessonCommentLike, LessonAttachment
from app.schemas.course import (
    CourseCreate, CourseUpdate, CourseResponse, CourseDetailResponse,
    ModuleCreate, ModuleUpdate, ModuleResponse, ModuleDetailResponse, LessonCreate, LessonUpdate, LessonResponse,
    LessonVideoCreate, LessonVideoResponse, LessonAttachmentCreate, LessonAttachmentUpdate, LessonAttachmentResponse,
    CommentCreate, CommentResponse, CommentLikeToggleResponse, PaginatedLessonCommentsResponse,
    PlatformThemeUpdate, PlatformThemeResponse
)
from app.api.v1.endpoints.users import get_current_user, require_admin_or_superadmin
from app.services.storage import upload_media_file, delete_media_file
from app.services.course_bundle_service import sync_course_bundles, attach_bundles_to_courses, get_effective_user_course_ids
from app.services.drip_content import apply_drip_content_to_course_modules
from app.services.lesson_comments_service import list_paginated_lesson_comments

router = APIRouter(prefix="/courses", tags=["Courses"])

from app.services.course_access import (
    is_user_course_active as _is_user_course_active,
    verify_student_course_access as _verify_student_course_access,
    attach_course_schedule_state as _attach_course_schedule_state,
    apply_course_update_fields as _apply_course_update_fields
)

BASE_UPLOAD_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))), "uploads")
THUMBNAILS_DIR = os.path.join(BASE_UPLOAD_DIR, "thumbnails")
VIDEOS_DIR = os.path.join(BASE_UPLOAD_DIR, "videos")
ATTACHMENTS_DIR = os.path.join(BASE_UPLOAD_DIR, "attachments")
PLATFORM_THEME_FILE = os.path.join(BASE_UPLOAD_DIR, "platform_theme.json")

os.makedirs(THUMBNAILS_DIR, exist_ok=True)
os.makedirs(VIDEOS_DIR, exist_ok=True)
os.makedirs(ATTACHMENTS_DIR, exist_ok=True)

def _get_saved_platform_bg_color(db: Session) -> str:
    """Obtém a cor de fundo global da Área de Membros."""
    if os.path.exists(PLATFORM_THEME_FILE):
        try:
            with open(PLATFORM_THEME_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if data.get("bg_color"):
                    return data["bg_color"]
        except Exception:
            pass
    first_course = db.query(Course).order_by(Course.id.desc()).first()
    if first_course and first_course.bg_color:
        return first_course.bg_color
    return "#090d16"

@router.get("/platform-theme", response_model=PlatformThemeResponse, tags=["Cursos e Módulos"], summary="Obter Tema Global da Plataforma")
def get_platform_theme(db: Session = Depends(get_db)):
    """Retorna a cor de fundo global configurada para a Área de Membros."""
    return {"bg_color": _get_saved_platform_bg_color(db)}

@router.patch("/platform-theme", response_model=PlatformThemeResponse, tags=["Cursos e Módulos"], summary="Atualizar Tema Global da Plataforma")
def update_platform_theme(
    theme_in: PlatformThemeUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Atualiza a cor de fundo global da Área de Membros e sincroniza com todos os cursos."""
    new_color = (theme_in.bg_color or "#090d16").strip()
    try:
        with open(PLATFORM_THEME_FILE, "w", encoding="utf-8") as f:
            json.dump({"bg_color": new_color}, f)
    except Exception:
        pass
    db.query(Course).update({Course.bg_color: new_color}, synchronize_session=False)
    db.commit()
    return {"bg_color": new_color}

# ============================================================================
# CURSOS (COURSES)
# ============================================================================

@router.get("", response_model=List[CourseResponse], tags=["Cursos e Módulos"], summary="Listar Cursos")
def list_courses(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Lista os cursos de acordo com o papel do usuário:
    - Superadmin e Admin visualizam todos os cursos cadastrados.
    - Alunos visualizam apenas os cursos que foram expressamente liberados para a sua conta e estão vigentes.
    - Demais usuários não visualizam nenhum curso.
    """
    if current_user.role in ["superadmin", "admin"]:
        courses = db.query(Course).order_by(Course.order_index.asc(), Course.id.desc()).offset(skip).limit(limit).all()
        for c in courses:
            setattr(c, "has_access", True)
        attach_bundles_to_courses(db, courses)
        _attach_course_schedule_state(courses)
        return courses

    if current_user.role == "aluno":
        user_course_ids = get_effective_user_course_ids(db, current_user.id)
        user_courses = db.query(UserCourse).filter(UserCourse.user_id == current_user.id).all()
        uc_map = {uc.course_id: uc for uc in user_courses}
        all_courses = db.query(Course).filter(Course.is_published == True).order_by(Course.order_index.asc(), Course.id.desc()).offset(skip).limit(limit).all()
        for c in all_courses:
            setattr(c, "has_access", c.id in user_course_ids)
            uc = uc_map.get(c.id)
            setattr(c, "expires_at", uc.expires_at if uc else None)
            setattr(c, "access_duration", uc.access_duration if uc else None)
        attach_bundles_to_courses(db, all_courses)
        _attach_course_schedule_state(all_courses)
        return all_courses

    return []

@router.post(
    "",
    response_model=CourseResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Cursos e Módulos"],
    summary="Criar Novo Curso ou Ferramenta",
    description="Cadastra um novo curso ou ferramenta na Área de Membros com suporte a pacotes inclusos."
)
def create_course(
    course_in: CourseCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin)
):
    """Cria um novo curso ou ferramenta na plataforma (apenas admin ou superadmin)."""
    global_bg = _get_saved_platform_bg_color(db)
    new_course = Course(
        title=course_in.title.strip(),
        description=course_in.description,
        thumbnail_url=course_in.thumbnail_url,
        cover_image_url=course_in.cover_image_url,
        cover_image_position=course_in.cover_image_position if course_in.cover_image_position is not None else 50,
        bg_color=course_in.bg_color or global_bg,
        is_published=course_in.is_published,
        is_free=bool(course_in.is_free),
        sales_page_url=course_in.sales_page_url.strip() if course_in.sales_page_url else None,
        order_index=course_in.order_index if course_in.order_index is not None else 0,
        agentflow_kb_id=course_in.agentflow_kb_id,
        agentflow_kb_name=course_in.agentflow_kb_name,
        item_type=course_in.item_type or "course",
        tool_url=course_in.tool_url.strip() if course_in.tool_url else None,
        bundle_title=course_in.bundle_title.strip() if course_in.bundle_title else None,
        watermark_enabled=course_in.watermark_enabled if course_in.watermark_enabled is not None else True,
        release_type=course_in.release_type or "immediate",
        release_date=course_in.release_date if course_in.release_type == "specific_date" else None,
        channel_release_type=course_in.channel_release_type or "immediate",
        channel_release_date=course_in.channel_release_date if course_in.channel_release_type == "specific_date" else None,
        locked_channels_json=json.dumps([str(ch).strip() for ch in (course_in.locked_channels or []) if ch]) if course_in.locked_channels else None
    )
    db.add(new_course)
    db.commit()
    db.refresh(new_course)
    if course_in.bundled_course_ids:
        sync_course_bundles(db, new_course.id, course_in.bundled_course_ids)
    attach_bundles_to_courses(db, [new_course])
    _attach_course_schedule_state([new_course])
    setattr(new_course, "has_access", True)
    return new_course

# MÓDULOS (MODULES)
@router.get(
    "/{course_id}",
    response_model=CourseDetailResponse,
    tags=["Cursos e Módulos"],
    summary="Obter Detalhes do Curso"
)
def get_course(
    course_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Retorna detalhes completos de um curso com seus módulos e aulas."""
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Curso não encontrado.")

    if current_user.role == "aluno":
        _verify_student_course_access(db, current_user.id, course_id)

    attach_bundles_to_courses(db, [course])
    _attach_course_schedule_state([course])
    apply_drip_content_to_course_modules(db, current_user, course.id, course.modules)
    return course

@router.patch(
    "/{course_id}",
    response_model=CourseResponse,
    tags=["Cursos e Módulos"],
    summary="Atualizar Curso ou Ferramenta",
    description="Atualiza título, descrição, capa, cor de fundo, ferramenta ou pacotes."
)
def update_course(
    course_id: int,
    course_update: CourseUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin)
):
    """Atualiza as informações de um curso ou ferramenta existente."""
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Curso não encontrado.")

    _apply_course_update_fields(db, course, course_update)

    db.commit()
    db.refresh(course)
    attach_bundles_to_courses(db, [course])
    _attach_course_schedule_state([course])
    setattr(course, "has_access", True)
    return course

@router.post(
    "/{course_id}/generate-ai-description",
    response_model=CourseResponse,
    tags=["Cursos e Módulos"],
    summary="Gerar Descrição do Curso com IA"
)
async def generate_course_ai_description(
    course_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin)
):
    """Gera automaticamente a descrição do curso analisando todos os seus módulos e conteúdos."""
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Curso não encontrado.")

    modules = db.query(Module).filter(Module.course_id == course_id).order_by(Module.order_index.asc()).all()
    if not modules:
        raise HTTPException(
            status_code=400,
            detail="O curso precisa ter pelo menos um módulo cadastrado para que a IA possa analisar e gerar a descrição."
        )

    modules_data = [
        {"title": m.title, "description": m.description or "", "lessons": [l.title for l in m.lessons] if m.lessons else []}
        for m in modules
    ]
    from app.services.ai_transcription_service import ai_transcription_service
    ai_desc = await ai_transcription_service.generate_course_description(course.title, modules_data)
    if ai_desc:
        course.description = ai_desc
        db.commit()
        db.refresh(course)

    setattr(course, "has_access", True)
    return course

@router.delete(
    "/{course_id}",
    tags=["Cursos e Módulos"],
    summary="Excluir Curso",
    description="Exclui um curso e remove permanentemente todos os módulos, aulas, vídeos e anexos vinculados."
)
def delete_course(
    course_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin)
):
    """Exclui um curso da plataforma e todos os módulos e aulas vinculados."""
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Curso não encontrado.")

    if course.thumbnail_url:
        delete_media_file(course.thumbnail_url)
    if course.cover_image_url:
        delete_media_file(course.cover_image_url)
    for mod in course.modules:
        if mod.image_url:
            delete_media_file(mod.image_url)
        for les in mod.lessons:
            for vid in les.videos:
                if vid.video_url:
                    delete_media_file(vid.video_url)
            for att in les.attachments:
                if att.file_url:
                    delete_media_file(att.file_url)
            if les.video_url:
                delete_media_file(les.video_url)
            if les.thumbnail_url:
                delete_media_file(les.thumbnail_url)

    db.delete(course)
    db.commit()
    return {"message": "Curso excluído com sucesso."}

# ============================================================================
# MÓDULOS (MODULES)
# ============================================================================

@router.get(
    "/{course_id}/modules",
    response_model=List[ModuleDetailResponse],
    tags=["Cursos e Módulos"],
    summary="Listar Módulos do Curso"
)
def list_course_modules(
    course_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Lista todos os módulos de um curso com suas respectivas aulas ordenadas."""
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Curso não encontrado.")

    if current_user.role == "aluno":
        _verify_student_course_access(db, current_user.id, course_id)

    modules = db.query(Module).filter(Module.course_id == course_id).order_by(Module.order_index.asc(), Module.id.asc()).all()
    apply_drip_content_to_course_modules(db, current_user, course_id, modules)
    return modules

@router.post(
    "/{course_id}/modules",
    response_model=ModuleResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Cursos e Módulos"],
    summary="Criar Módulo no Curso"
)
def create_module(
    course_id: int,
    module_in: ModuleCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin)
):
    """Cria um novo módulo dentro de um curso."""
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Curso não encontrado.")

    new_module = Module(
        course_id=course_id,
        title=module_in.title.strip(),
        description=module_in.description,
        image_url=module_in.image_url,
        order_index=module_in.order_index or 0,
        release_type=module_in.release_type or 'immediate',
        release_days=module_in.release_days or 0,
        release_date=module_in.release_date,
        required_tier=module_in.required_tier.strip() if module_in.required_tier else None
    )
    db.add(new_module)
    db.commit()
    db.refresh(new_module)
    return new_module

@router.api_route(
    "/{course_id}/modules/{module_id}",
    methods=["PATCH", "PUT"],
    response_model=ModuleResponse,
    tags=["Cursos e Módulos"],
    summary="Atualizar Módulo"
)
def update_module(
    course_id: int,
    module_id: int,
    module_in: ModuleUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin)
):
    """Atualiza título, descrição, capa ou ordem de um módulo."""
    module = db.query(Module).filter(Module.id == module_id, Module.course_id == course_id).first()
    if not module:
        raise HTTPException(status_code=404, detail="Módulo não encontrado neste curso.")

    if module_in.title is not None:
        module.title = module_in.title.strip()
    if module_in.description is not None:
        module.description = module_in.description
    if module_in.image_url is not None:
        if module.image_url and module.image_url != module_in.image_url:
            delete_media_file(module.image_url)
        module.image_url = module_in.image_url or None
    if module_in.order_index is not None:
        module.order_index = module_in.order_index
    if module_in.release_type is not None:
        module.release_type = module_in.release_type
    if module_in.release_days is not None:
        module.release_days = module_in.release_days
    if module_in.release_date is not None:
        module.release_date = module_in.release_date
    if getattr(module_in, "required_tier", None) is not None:
        module.required_tier = module_in.required_tier.strip() if module_in.required_tier else None

    db.commit()
    db.refresh(module)
    return module

@router.delete(
    "/{course_id}/modules/{module_id}",
    tags=["Cursos e Módulos"],
    summary="Excluir Módulo"
)
def delete_module(
    course_id: int,
    module_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin)
):
    """Exclui um módulo e todas as suas aulas."""
    module = db.query(Module).filter(Module.id == module_id, Module.course_id == course_id).first()
    if not module:
        raise HTTPException(status_code=404, detail="Módulo não encontrado neste curso.")

    if module.image_url:
        delete_media_file(module.image_url)

    db.delete(module)
    db.commit()
    return {"message": "Módulo excluído com sucesso."}

@router.post(
    "/{course_id}/modules/{module_id}/generate-ai-overview",
    response_model=ModuleResponse,
    tags=["Cursos e Módulos"],
    summary="Gerar Título e Descrição do Módulo com IA"
)
async def generate_module_ai_overview(
    course_id: int,
    module_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin)
):
    """Gera automaticamente um título atrativo e descrição pedagógica para o módulo via GPT-4o-mini."""
    module = db.query(Module).filter(Module.id == module_id, Module.course_id == course_id).first()
    if not module:
        raise HTTPException(status_code=404, detail="Módulo não encontrado neste curso.")

    lessons = db.query(Lesson).filter(Lesson.module_id == module_id).order_by(Lesson.order_index.asc()).all()
    if not lessons:
        raise HTTPException(
            status_code=400,
            detail="O módulo precisa ter pelo menos uma aula cadastrada para que a IA possa analisar e gerar o título e a descrição."
        )

    lessons_data = []
    for les in lessons:
        summary_text = ""
        transcript_text = ""
        if les.transcription:
            if les.transcription.summary_executive:
                summary_text = les.transcription.summary_executive
            elif les.transcription.summary_markdown:
                summary_text = les.transcription.summary_markdown[:400]
            if les.transcription.full_transcript:
                transcript_text = les.transcription.full_transcript[:1200]
        elif les.description:
            summary_text = les.description[:300]

        lessons_data.append({
            "title": les.title,
            "summary": summary_text,
            "transcript": transcript_text
        })

    from app.services.ai_transcription_service import ai_transcription_service
    ai_result = await ai_transcription_service.generate_module_overview(module.title, lessons_data)

    if ai_result.get("title"):
        module.title = ai_result["title"]
    if ai_result.get("description"):
        module.description = ai_result["description"]

    db.commit()
    db.refresh(module)
    return module

# ============================================================================
# AULAS (LESSONS)
# ============================================================================


def _sync_lesson_video_parts(db: Session, lesson: Lesson, videos_in, old_cache: dict = None):
    """Persiste partes de vídeo isolando descrições de partes adicionais (order_index > 0)."""
    cache = old_cache or {}
    main_desc_clean = (lesson.description or "").strip()
    for idx, v in enumerate(videos_in):
        cached_entry = cache.get(v.video_url)
        cached_txt = cached_entry[0] if isinstance(cached_entry, tuple) else cached_entry
        cached_sum = cached_entry[1] if isinstance(cached_entry, tuple) else None
        part_order = v.order_index if v.order_index is not None else idx
        raw_desc = v.description.strip() if v.description else ""
        if part_order == 0:
            part_desc = raw_desc or lesson.description
        elif raw_desc and (cached_txt or raw_desc != main_desc_clean):
            part_desc = raw_desc
        else:
            part_desc = None
        db.add(LessonVideo(
            lesson_id=lesson.id, order_index=part_order, duration=v.duration,
            language=v.language or "pt", language_label=v.language_label or f"Parte {idx + 1}",
            title=v.title.strip() if v.title else f"Parte {idx + 1}", description=part_desc,
            video_url=v.video_url, video_type=v.video_type or "upload",
            transcript_text=cached_txt, transcribed_video_url=v.video_url if cached_txt else None,
            summary_data_json=cached_sum if cached_txt else None
        ))


@router.post(
    "/{course_id}/modules/{module_id}/lessons",
    response_model=LessonResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Cursos e Módulos"],
    summary="Criar Aula no Módulo"
)
def create_lesson(
    course_id: int,
    module_id: int,
    lesson_in: LessonCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin)
):
    """Cria uma nova aula dentro de um módulo com suporte a múltiplos idiomas."""
    module = db.query(Module).filter(Module.id == module_id, Module.course_id == course_id).first()
    if not module:
        raise HTTPException(status_code=404, detail="Módulo não encontrado neste curso.")

    # Se vierem vídeos multilíngues, define o vídeo principal como o primeiro da lista
    main_video_url = lesson_in.video_url
    main_video_type = lesson_in.video_type or "url"
    if lesson_in.videos and len(lesson_in.videos) > 0:
        main_video_url = lesson_in.videos[0].video_url
        main_video_type = lesson_in.videos[0].video_type or "upload"

    new_lesson = Lesson(
        module_id=module_id,
        title=lesson_in.title.strip(),
        description=lesson_in.description,
        video_type=main_video_type,
        video_url=main_video_url,
        thumbnail_url=lesson_in.thumbnail_url,
        duration=lesson_in.duration,
        order_index=lesson_in.order_index or 0,
        availability_status=lesson_in.availability_status or "available",
        content_type=lesson_in.content_type or "video",
        text_content=lesson_in.text_content,
        passing_score_pct=lesson_in.passing_score_pct if lesson_in.passing_score_pct is not None else 70,
        import_identifier=lesson_in.import_identifier.strip() if lesson_in.import_identifier else lesson_in.title.strip(),
        release_type=lesson_in.release_type or "immediate",
        release_days=lesson_in.release_days or 0,
        release_date=lesson_in.release_date
    )
    db.add(new_lesson)
    db.commit()
    db.refresh(new_lesson)

    # Persiste os vídeos / partes da aula
    if lesson_in.videos:
        _sync_lesson_video_parts(db, new_lesson, lesson_in.videos)
        db.commit()
        db.refresh(new_lesson)
    elif new_lesson.video_url:
        db.add(LessonVideo(
            lesson_id=new_lesson.id,
            order_index=0,
            duration=new_lesson.duration,
            language="pt",
            language_label="Parte 1",
            title=new_lesson.title,
            description=new_lesson.description,
            video_url=new_lesson.video_url,
            video_type=new_lesson.video_type or "upload"
        ))
        db.commit()
        db.refresh(new_lesson)

    if lesson_in.attachments:
        for att in lesson_in.attachments:
            db.add(LessonAttachment(
                lesson_id=new_lesson.id,
                title=att.title.strip() if att.title else "Documento",
                description=att.description.strip() if att.description else None,
                file_url=att.file_url,
                file_type=att.file_type,
                file_size_bytes=att.file_size_bytes
            ))
        db.commit()
        db.refresh(new_lesson)

    return new_lesson

@router.patch(
    "/{course_id}/modules/{module_id}/lessons/{lesson_id}",
    response_model=LessonResponse,
    tags=["Cursos e Módulos"],
    summary="Atualizar Aula"
)
def update_lesson(
    course_id: int,
    module_id: int,
    lesson_id: int,
    lesson_in: LessonUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin)
):
    """Atualiza as informações de uma aula e sua lista de vídeos e anexos."""
    lesson = db.query(Lesson).filter(Lesson.id == lesson_id, Lesson.module_id == module_id).first()
    if not lesson:
        raise HTTPException(status_code=404, detail="Aula não encontrada neste módulo.")

    if lesson_in.title is not None:
        lesson.title = lesson_in.title.strip()
    if lesson_in.description is not None:
        lesson.description = lesson_in.description
    if lesson_in.duration is not None:
        lesson.duration = lesson_in.duration
    if lesson_in.order_index is not None:
        lesson.order_index = lesson_in.order_index
    if lesson_in.availability_status is not None:
        lesson.availability_status = lesson_in.availability_status
    if lesson_in.content_type is not None:
        lesson.content_type = lesson_in.content_type
    if lesson_in.text_content is not None:
        lesson.text_content = lesson_in.text_content
    if lesson_in.passing_score_pct is not None:
        lesson.passing_score_pct = lesson_in.passing_score_pct
    if lesson_in.thumbnail_url is not None:
        if lesson.thumbnail_url and lesson.thumbnail_url != lesson_in.thumbnail_url:
            delete_media_file(lesson.thumbnail_url)
        lesson.thumbnail_url = lesson_in.thumbnail_url.strip() if lesson_in.thumbnail_url else None
    if lesson_in.import_identifier is not None:
        lesson.import_identifier = lesson_in.import_identifier.strip() if lesson_in.import_identifier else None
    if lesson_in.release_type is not None: lesson.release_type = lesson_in.release_type
    if lesson_in.release_days is not None: lesson.release_days = lesson_in.release_days
    if lesson_in.release_date is not None: lesson.release_date = lesson_in.release_date

    if lesson_in.videos is not None:
        # Preserva cache de transcrição e resumo das partes cuja video_url não mudou
        old_cache = {v.video_url: (v.transcript_text, v.summary_data_json) for v in lesson.videos if v.transcript_text and v.transcribed_video_url == v.video_url}
        db.query(LessonVideo).filter(LessonVideo.lesson_id == lesson_id).delete()
        _sync_lesson_video_parts(db, lesson, lesson_in.videos, old_cache)
        if lesson_in.videos:
            lesson.video_url = lesson_in.videos[0].video_url
            lesson.video_type = lesson_in.videos[0].video_type or "upload"
        else:
            lesson.video_url = None
    else:
        if lesson_in.video_type is not None:
            lesson.video_type = lesson_in.video_type
        if lesson_in.video_url is not None:
            lesson.video_url = lesson_in.video_url
            for v in lesson.videos:
                if (v.order_index or 0) == 0 and (v.language == "pt" or len(lesson.videos) == 1):
                    v.video_url = lesson_in.video_url
        if lesson_in.title is not None or lesson_in.description is not None:
            for v in lesson.videos:
                if (v.order_index or 0) == 0 and (v.language == "pt" or len(lesson.videos) == 1):
                    if lesson_in.title is not None:
                        v.title = lesson.title
                    if lesson_in.description is not None:
                        v.description = lesson.description

    if lesson_in.attachments is not None:
        existing_attachments = db.query(LessonAttachment).filter(LessonAttachment.lesson_id == lesson_id).all()
        new_urls = {att.file_url for att in lesson_in.attachments}
        for old_att in existing_attachments:
            if old_att.file_url not in new_urls and old_att.file_url:
                delete_media_file(old_att.file_url)

        db.query(LessonAttachment).filter(LessonAttachment.lesson_id == lesson_id).delete()
        for att in lesson_in.attachments:
            db.add(LessonAttachment(
                lesson_id=lesson_id,
                title=att.title.strip() if att.title else "Documento",
                description=att.description.strip() if att.description else None,
                file_url=att.file_url,
                file_type=att.file_type,
                file_size_bytes=att.file_size_bytes
            ))

    db.commit()
    db.refresh(lesson)
    return lesson

@router.delete(
    "/{course_id}/modules/{module_id}/lessons/{lesson_id}",
    tags=["Cursos e Módulos"],
    summary="Excluir Aula"
)
def delete_lesson(
    course_id: int,
    module_id: int,
    lesson_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin)
):
    """Exclui uma aula específica e todos os seus vídeos e anexos em nuvem."""
    lesson = db.query(Lesson).filter(Lesson.id == lesson_id, Lesson.module_id == module_id).first()
    if not lesson:
        raise HTTPException(status_code=404, detail="Aula não encontrada neste módulo.")

    for vid in lesson.videos:
        if vid.video_url:
            delete_media_file(vid.video_url)
    if lesson.video_url:
        delete_media_file(lesson.video_url)

    for att in lesson.attachments:
        if att.file_url:
            delete_media_file(att.file_url)

    if lesson.thumbnail_url:
        delete_media_file(lesson.thumbnail_url)

    db.delete(lesson)
    db.commit()
    return {"message": "Aula excluída com sucesso."}

@router.post("/{course_id}/modules/{module_id}/lessons/{lesson_id}/attachments", response_model=LessonAttachmentResponse, status_code=status.HTTP_201_CREATED, tags=["Cursos e Módulos"], summary="Adicionar Anexo na Aula")
def add_lesson_attachment(
    course_id: int,
    module_id: int,
    lesson_id: int,
    att_in: LessonAttachmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin)
):
    """Adiciona um anexo a uma aula já existente."""
    lesson = db.query(Lesson).filter(Lesson.id == lesson_id, Lesson.module_id == module_id).first()
    if not lesson:
        raise HTTPException(status_code=404, detail="Aula não encontrada neste módulo.")

    new_att = LessonAttachment(
        lesson_id=lesson_id,
        video_id=att_in.video_id,
        title=att_in.title.strip() if att_in.title else "Documento",
        file_url=att_in.file_url,
        file_type=att_in.file_type,
        file_size_bytes=att_in.file_size_bytes
    )
    db.add(new_att)
    db.commit()
    db.refresh(new_att)
    return new_att

@router.delete("/{course_id}/modules/{module_id}/lessons/{lesson_id}/attachments/{attachment_id}", tags=["Cursos e Módulos"], summary="Excluir Anexo da Aula")
def delete_lesson_attachment(
    course_id: int,
    module_id: int,
    lesson_id: int,
    attachment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin)
):
    """Exclui um documento anexo da aula e limpa do Backblaze B2."""
    att = db.query(LessonAttachment).filter(
        LessonAttachment.id == attachment_id,
        LessonAttachment.lesson_id == lesson_id
    ).first()
    if not att:
        raise HTTPException(status_code=404, detail="Anexo não encontrado.")

    if att.file_url:
        delete_media_file(att.file_url)

    db.delete(att)
    db.commit()
    return {"message": "Anexo excluído com sucesso."}

@router.patch("/{course_id}/modules/{module_id}/lessons/{lesson_id}/attachments/{attachment_id}", response_model=LessonAttachmentResponse, tags=["Cursos e Módulos"], summary="Renomear Anexo da Aula")
def update_lesson_attachment(
    course_id: int,
    module_id: int,
    lesson_id: int,
    attachment_id: int,
    att_in: LessonAttachmentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin)
):
    """Atualiza o nome (título) ou descrição de um anexo da aula."""
    att = db.query(LessonAttachment).filter(
        LessonAttachment.id == attachment_id,
        LessonAttachment.lesson_id == lesson_id
    ).first()
    if not att:
        raise HTTPException(status_code=404, detail="Anexo não encontrado nesta aula.")
    if att_in.title is not None:
        clean_title = att_in.title.strip()
        if not clean_title:
            raise HTTPException(status_code=400, detail="O nome do material não pode ser vazio.")
        att.title = clean_title
    if att_in.description is not None:
        att.description = att_in.description.strip() if att_in.description else None
    db.commit()
    db.refresh(att)
    return att

# ============================================================================
# COMENTÁRIOS DE AULAS (LESSON COMMENTS)
# ============================================================================

@router.get(
    "/{course_id}/modules/{module_id}/lessons/{lesson_id}/comments",
    response_model=PaginatedLessonCommentsResponse,
    tags=["Comentários da Aula"],
    summary="Listar Comentários da Aula"
)
def list_lesson_comments(
    course_id: int,
    module_id: int,
    lesson_id: int,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    target_comment_id: Optional[int] = Query(None, ge=1),
    video_id: Optional[int] = Query(None, ge=1),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Lista comentários raiz da aula paginados no banco com suas respectivas respostas e curtidas."""
    if current_user.role == "aluno":
        _verify_student_course_access(db, current_user.id, course_id)

    return list_paginated_lesson_comments(
        db=db,
        lesson_id=lesson_id,
        current_user_id=current_user.id,
        page=page,
        limit=limit,
        target_comment_id=target_comment_id,
        video_id=video_id,
    )

@router.post(
    "/{course_id}/modules/{module_id}/lessons/{lesson_id}/comments/{comment_id}/like",
    response_model=CommentLikeToggleResponse,
    tags=["Comentários da Aula"],
    summary="Curtir / Descurtir Comentário da Aula"
)
def toggle_lesson_comment_like(
    course_id: int,
    module_id: int,
    lesson_id: int,
    comment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Alterna a curtida em um comentário ou resposta de aula pelo usuário autenticado."""
    if current_user.role == "aluno":
        _verify_student_course_access(db, current_user.id, course_id)

    comment = db.query(LessonComment).filter(
        LessonComment.id == comment_id,
        LessonComment.lesson_id == lesson_id
    ).first()
    if not comment:
        raise HTTPException(status_code=404, detail="Comentário não encontrado.")

    existing_like = db.query(LessonCommentLike).filter(
        LessonCommentLike.comment_id == comment_id,
        LessonCommentLike.user_id == current_user.id
    ).first()

    if existing_like:
        db.delete(existing_like)
        db.commit()
        liked_by_me = False
    else:
        new_like = LessonCommentLike(
            comment_id=comment_id,
            user_id=current_user.id
        )
        db.add(new_like)
        db.commit()
        liked_by_me = True

        try:
            from app.services.gamification_service import award_points
            comment_author = db.query(User).filter(User.id == comment.user_id).first()
            if comment_author and comment_author.id != current_user.id and comment_author.role == "aluno":
                award_points(db, comment_author, "comment_like_received", reference_id=comment.id)
        except Exception as g_exc:
            logger.error(f"Erro ao atribuir pontos de gamificação por curtida em comentário: {g_exc}")

    count = db.query(func.count(LessonCommentLike.id)).filter(LessonCommentLike.comment_id == comment_id).scalar() or 0
    return CommentLikeToggleResponse(
        comment_id=comment_id,
        likes_count=count,
        liked_by_me=liked_by_me,
        liked=liked_by_me
    )

@router.post(
    "/{course_id}/modules/{module_id}/lessons/{lesson_id}/comments",
    response_model=CommentResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Comentários da Aula"],
    summary="Criar Comentário ou Resposta"
)
def create_lesson_comment(
    course_id: int,
    module_id: int,
    lesson_id: int,
    comment_in: CommentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Cria um novo comentário ou resposta em uma aula."""
    if not comment_in.content or not comment_in.content.strip():
        raise HTTPException(status_code=400, detail="O comentário não pode ser vazio.")

    if current_user.role == "aluno":
        _verify_student_course_access(db, current_user.id, course_id)

    lesson = db.query(Lesson).filter(Lesson.id == lesson_id, Lesson.module_id == module_id).first()
    if not lesson:
        raise HTTPException(status_code=404, detail="Aula não encontrada.")

    parent_id = None
    if comment_in.parent_id:
        parent = db.query(LessonComment).filter(
            LessonComment.id == comment_in.parent_id,
            LessonComment.lesson_id == lesson_id
        ).first()
        if not parent:
            raise HTTPException(status_code=404, detail="Comentário original não encontrado.")
        # Mantém estrutura de 1 nível de respostas: se o alvo já for resposta, ancora na raiz
        parent_id = parent.parent_id if parent.parent_id is not None else parent.id

    new_comment = LessonComment(
        lesson_id=lesson_id,
        video_id=comment_in.video_id,
        user_id=current_user.id,
        parent_id=parent_id,
        content=comment_in.content.strip()
    )
    db.add(new_comment)

    # Se um admin/superadmin responder a um comentário, marca automaticamente o comentário raiz como lido
    if parent_id is not None and current_user.role in ["admin", "superadmin"]:
        from app.models.course import utc_now
        parent_root = db.query(LessonComment).filter(LessonComment.id == parent_id).first()
        if parent_root and not parent_root.is_read_by_admin:
            parent_root.is_read_by_admin = True
            parent_root.read_at = utc_now()
            parent_root.read_by_user_id = current_user.id

    db.commit()
    db.refresh(new_comment)
    return new_comment

@router.delete(
    "/{course_id}/modules/{module_id}/lessons/{lesson_id}/comments/{comment_id}",
    tags=["Comentários da Aula"],
    summary="Excluir Comentário da Aula"
)
def delete_lesson_comment(
    course_id: int,
    module_id: int,
    lesson_id: int,
    comment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Exclui um comentário de aula. Alunos podem excluir seus próprios comentários, e admins podem moderar qualquer comentário."""
    comment = db.query(LessonComment).filter(
        LessonComment.id == comment_id,
        LessonComment.lesson_id == lesson_id
    ).first()
    if not comment:
        raise HTTPException(status_code=404, detail="Comentário não encontrado.")

    is_author = comment.user_id == current_user.id
    is_admin = current_user.role in ["superadmin", "admin"]

    if not is_author and not is_admin:
        raise HTTPException(status_code=403, detail="Você não tem permissão para excluir este comentário.")

    db.delete(comment)
    db.commit()
    return {"message": "Comentário excluído com sucesso."}

