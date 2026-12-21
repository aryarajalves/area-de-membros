"""
Camada de Negócio e Schemas das Ferramentas MCP (Model Context Protocol) — Tier 2.
Expõe leitura estruturada de grade/metadados do curso, busca semântica RAG na base de conhecimento,
aprofundamento por aula e consulta de acesso comercial do aluno com links de venda.
"""
import inspect
import json
import unicodedata
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.logger import logger
from app.models.course import (
    Course,
    Lesson,
    LessonAttachment,
    LessonTranscription,
    LessonVideo,
    Module,
    UserCourse,
)
from app.models.course_upsell import CourseUpsellOffer
from app.models.tutor_ia import AiKnowledgeChunk
from app.services.ai_multipart_transcription_service import _parse_duration_str_to_seconds
from app.services.ai_rag_service import search_rag_chunks
from app.services.certificate_workload import build_certificate_mcp_payload
from app.services.course_bundle_service import is_user_course_active
from app.services.course_superadmin_audit import (
    compute_lesson_rag_status,
    get_ordered_main_language_parts,
)
from app.services.mcp_tier1_service import _build_full_url, _resolve_student


def _build_lesson_url(course_id: Optional[int], lesson_id: Optional[int]) -> Optional[str]:
    """Monta a URL direta da aula no frontend (deep-link ?tab=courses&courseId=...&lessonId=...)."""
    if not course_id or not lesson_id:
        return None
    return _build_full_url(f"/?tab=courses&courseId={course_id}&lessonId={lesson_id}")


def _format_duration_human(total_seconds: int) -> str:
    """Formata duração em segundos para formato legível (ex: '12h 35min', '45min')."""
    secs = max(0, int(total_seconds or 0))
    if secs == 0:
        return "0min"
    total_minutes = secs // 60
    if total_minutes == 0:
        return f"{secs}s"
    hours, minutes = divmod(total_minutes, 60)
    if hours > 0 and minutes > 0:
        return f"{hours}h {minutes}min"
    if hours > 0:
        return f"{hours}h"
    return f"{minutes}min"


def _compute_lesson_duration_seconds(
    lesson: Lesson,
    videos: List[LessonVideo],
    transcription: Optional[LessonTranscription],
) -> int:
    """Calcula a duração real da aula em segundos (vídeos multiparte > duração da aula > áudio transcrito)."""
    if videos:
        pt_parts = [v for v in videos if (v.language or "pt") == "pt"]
        if pt_parts:
            main_parts = sorted(pt_parts, key=lambda v: (v.order_index or 0, v.id or 0))
        else:
            first_lang = videos[0].language
            main_parts = sorted(
                [v for v in videos if v.language == first_lang],
                key=lambda v: (v.order_index or 0, v.id or 0),
            )
        parts_total = sum(int(round(_parse_duration_str_to_seconds(v.duration))) for v in main_parts)
        if parts_total > 0:
            return parts_total

    lesson_dur = int(round(_parse_duration_str_to_seconds(lesson.duration)))
    if lesson_dur > 0:
        return lesson_dur

    if transcription and getattr(transcription, "audio_duration_seconds", None):
        audio_dur = int(round(float(transcription.audio_duration_seconds)))
        if audio_dur > 0:
            return audio_dur

    return 0


def _parse_json_safe(raw: Optional[str], default: Any) -> Any:
    """Faz parse seguro de campos JSON, mantendo fallback legível para texto puro."""
    if not raw or not str(raw).strip():
        return default
    text = str(raw).strip()
    try:
        return json.loads(text)
    except Exception:
        if isinstance(default, list):
            lines = [line.strip("-• ").strip() for line in text.splitlines() if line.strip()]
            return lines if lines else [text]
        return text


def _get_upsell_url_map(db: Session, course_ids: Optional[List[int]] = None) -> Dict[int, str]:
    """Mapeia target_course_id -> button_url de ofertas de upsell ativas como fallback de venda."""
    query = db.query(CourseUpsellOffer).filter(
        CourseUpsellOffer.is_active == True,
        CourseUpsellOffer.button_url.isnot(None),
        CourseUpsellOffer.button_url != "",
    )
    if course_ids is not None:
        if not course_ids:
            return {}
        query = query.filter(CourseUpsellOffer.target_course_id.in_(course_ids))

    offers = query.order_by(CourseUpsellOffer.id.asc()).all()
    url_map: Dict[int, str] = {}
    for offer in offers:
        btn = (offer.button_url or "").strip()
        if btn and offer.target_course_id not in url_map:
            url_map[offer.target_course_id] = btn
    return url_map


def _resolve_course_sales_url(
    db: Session,
    course: Course,
    upsell_url_map: Optional[Dict[int, str]] = None,
) -> Optional[str]:
    """Retorna sales_page_url do curso ou fallback de uma oferta de upsell ativa."""
    direct = (course.sales_page_url or "").strip()
    if direct:
        return direct
    if upsell_url_map is not None:
        return upsell_url_map.get(course.id)
    fallback_map = _get_upsell_url_map(db, [course.id])
    return fallback_map.get(course.id)


def _normalize_text(text: Optional[str]) -> str:
    """Remove acentos e normaliza texto para comparação case-insensitive."""
    if not text:
        return ""
    decomposed = unicodedata.normalize("NFKD", str(text))
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return stripped.lower().strip()


def _resolve_course_by_id_or_name(
    db: Session,
    course_id: Optional[int],
    course_name: Optional[str],
    require_one: bool = True,
) -> Optional[Course]:
    """Localiza um curso por ID ou nome (case-insensitive e sem acento)."""
    cleaned_name = course_name.strip() if course_name else ""
    if course_id is None and not cleaned_name:
        if require_one:
            raise ValueError("Informe 'course_id' ou 'course_name'.")
        return None

    if course_id is not None:
        course = db.query(Course).filter(Course.id == course_id).first()
        if not course:
            raise ValueError(f"Curso ID {course_id} não encontrado.")
        return course

    norm_query = _normalize_text(cleaned_name)
    candidates = (
        db.query(Course.id, Course.title, Course.order_index)
        .order_by(Course.order_index.asc(), Course.id.asc())
        .all()
    )

    exact_id: Optional[int] = None
    partial_id: Optional[int] = None
    for cid, title, _ in candidates:
        norm_title = _normalize_text(title)
        if norm_title == norm_query:
            exact_id = cid
            break
        if partial_id is None and norm_query in norm_title:
            partial_id = cid

    target_id = exact_id or partial_id
    if target_id is None:
        available_titles = [title for _, title, _ in candidates[:12] if title]
        hint = (
            f" Cursos disponíveis: {', '.join(available_titles)}."
            if available_titles
            else ""
        )
        raise ValueError(f"Curso '{cleaned_name}' não encontrado.{hint}")

    return db.query(Course).filter(Course.id == target_id).first()


# ==============================================================================
# Schemas Pydantic estritos das 4 Tools MCP Tier 2
# ==============================================================================

class GetCourseCurriculumInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    course_id: Optional[int] = Field(default=None, ge=1)
    course_name: Optional[str] = Field(default=None, max_length=150)
    module_id: Optional[int] = Field(default=None, ge=1)
    module_ids: Optional[List[int]] = Field(default=None, max_length=50)
    lesson_query: Optional[str] = Field(default=None, max_length=150)
    include_lessons: bool = False
    include_descriptions: bool = False


class SearchCourseKnowledgeInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str = Field(..., min_length=2, max_length=500)
    course_id: Optional[int] = Field(default=None, ge=1)
    course_name: Optional[str] = Field(default=None, max_length=150)
    top_k: int = Field(default=4, ge=1, le=20)
    min_similarity: float = Field(default=0.30, ge=0.0, le=1.0)
    enable_multi_query: bool = False


class GetLessonKnowledgeInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lesson_id: int = Field(..., ge=1)
    include_transcript: bool = False
    include_qa_pairs: bool = True


class GetStudentCourseAccessInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    student_id: Optional[int] = Field(default=None, ge=1)
    student_email: Optional[EmailStr] = None
    course_id: Optional[int] = Field(default=None, ge=1)
    course_name: Optional[str] = Field(default=None, max_length=150)
    include_unpublished: bool = False


# ==============================================================================
# Implementação das 4 Tools MCP Tier 2
# ==============================================================================

def tool_get_course_curriculum(args: GetCourseCurriculumInput, db: Session) -> Dict[str, Any]:
    """Retorna a grade completa do curso com metadados, durações reais e cobertura RAG."""
    course = _resolve_course_by_id_or_name(db, args.course_id, args.course_name, require_one=True)
    modules = (
        db.query(Module)
        .filter(Module.course_id == course.id)
        .order_by(Module.order_index.asc(), Module.id.asc())
        .all()
    )
    module_ids = [m.id for m in modules]

    lessons_by_module: Dict[int, List[Lesson]] = {mid: [] for mid in module_ids}
    all_lessons: List[Lesson] = []
    if module_ids:
        all_lessons = (
            db.query(Lesson)
            .filter(Lesson.module_id.in_(module_ids))
            .order_by(Lesson.order_index.asc(), Lesson.id.asc())
            .all()
        )
        for lesson in all_lessons:
            lessons_by_module.setdefault(lesson.module_id, []).append(lesson)

    lesson_ids = [l.id for l in all_lessons]
    videos_by_lesson: Dict[int, List[LessonVideo]] = {}
    transcriptions_by_lesson: Dict[int, LessonTranscription] = {}
    chunks_count_by_lesson: Dict[int, int] = {}

    if lesson_ids:
        for vid in (
            db.query(LessonVideo)
            .filter(LessonVideo.lesson_id.in_(lesson_ids))
            .order_by(LessonVideo.order_index.asc(), LessonVideo.id.asc())
            .all()
        ):
            videos_by_lesson.setdefault(vid.lesson_id, []).append(vid)

        for tr in (
            db.query(LessonTranscription)
            .filter(LessonTranscription.lesson_id.in_(lesson_ids))
            .all()
        ):
            transcriptions_by_lesson[tr.lesson_id] = tr

        chunk_rows = (
            db.query(AiKnowledgeChunk.lesson_id, func.count(AiKnowledgeChunk.id))
            .filter(AiKnowledgeChunk.lesson_id.in_(lesson_ids))
            .group_by(AiKnowledgeChunk.lesson_id)
            .all()
        )
        chunks_count_by_lesson = {lid: int(cnt) for lid, cnt in chunk_rows}

    module_id_set = {m.id for m in modules}
    target_module_ids: Optional[set] = None
    if args.module_id is not None or args.module_ids is not None:
        requested_ids: List[int] = []
        if args.module_id is not None:
            requested_ids.append(args.module_id)
        if args.module_ids is not None:
            for mid in args.module_ids:
                if mid < 1:
                    raise ValueError(f"ID de módulo inválido: {mid}.")
                requested_ids.append(mid)
        invalid_ids = sorted(set(requested_ids) - module_id_set)
        if invalid_ids:
            raise ValueError(
                f"Módulo(s) ID {invalid_ids} não pertence(m) ao curso '{course.title}'."
            )
        target_module_ids = set(requested_ids)

    norm_lesson_query = _normalize_text(args.lesson_query)
    has_lesson_query = bool(norm_lesson_query)
    should_include_lessons = args.include_lessons or (target_module_ids is not None) or has_lesson_query

    total_duration_seconds = 0
    transcribed_lessons = 0
    summarized_lessons = 0
    indexed_lessons = 0
    total_chunks = 0
    matched_lessons_count = 0
    modules_payload: List[Dict[str, Any]] = []

    for mod_idx, mod in enumerate(modules, start=1):
        mod_lessons = lessons_by_module.get(mod.id, [])
        mod_duration_seconds = 0
        lessons_payload: List[Dict[str, Any]] = []
        mod_in_target = target_module_ids is None or mod.id in target_module_ids

        for lesson_idx, lesson in enumerate(mod_lessons, start=1):
            tr = transcriptions_by_lesson.get(lesson.id)
            vids = videos_by_lesson.get(lesson.id, [])
            dur_sec = _compute_lesson_duration_seconds(lesson, vids, tr)
            mod_duration_seconds += dur_sec

            has_transcript = bool(
                (tr and (tr.full_transcript or "").strip())
                or (lesson.content_type == "text" and (lesson.text_content or "").strip())
            )
            has_summary = bool(tr and (tr.summary_markdown or "").strip())
            chunks_cnt = chunks_count_by_lesson.get(lesson.id, 0)
            main_parts = get_ordered_main_language_parts(vids)
            rag_info = compute_lesson_rag_status(vids, tr, chunks_cnt)
            is_indexed = rag_info["rag_indexed"]

            if has_transcript:
                transcribed_lessons += 1
            if has_summary:
                summarized_lessons += 1
            if is_indexed:
                indexed_lessons += 1
            if chunks_cnt > 0:
                total_chunks += chunks_cnt

            lesson_matches = True
            if has_lesson_query:
                lesson_matches = (
                    norm_lesson_query in _normalize_text(lesson.title)
                    or norm_lesson_query in _normalize_text(lesson.description)
                )

            if should_include_lessons and mod_in_target and lesson_matches:
                if has_lesson_query:
                    matched_lessons_count += 1
                lesson_entry: Dict[str, Any] = {
                    "id": lesson.id,
                    "lesson_number": lesson_idx,
                    "order_index": lesson.order_index or 0,
                    "title": lesson.title,
                    "lesson_url": _build_lesson_url(course.id, lesson.id),
                    "content_type": lesson.content_type or "video",
                    "duration_seconds": dur_sec,
                    "duration_formatted": _format_duration_human(dur_sec),
                    "has_transcript": has_transcript,
                    "has_summary": has_summary,
                    "is_indexed": is_indexed,
                }
                if len(main_parts) > 1:
                    lesson_entry["parts_count"] = len(main_parts)
                if rag_info["rag_status"] != "indexed":
                    lesson_entry["rag_status"] = rag_info["rag_status"]
                if args.include_descriptions and lesson.description:
                    lesson_entry["description"] = lesson.description
                lessons_payload.append(lesson_entry)

        total_duration_seconds += mod_duration_seconds
        if not mod_in_target:
            continue
        if has_lesson_query and not lessons_payload:
            continue

        mod_entry: Dict[str, Any] = {
            "id": mod.id,
            "module_number": mod_idx,
            "title": mod.title,
            "order_index": mod.order_index or 0,
            "lessons_count": len(mod_lessons),
            "duration_seconds": mod_duration_seconds,
            "duration_hours": round(mod_duration_seconds / 3600, 2),
            "duration_formatted": _format_duration_human(mod_duration_seconds),
        }
        if args.include_descriptions and mod.description:
            mod_entry["description"] = mod.description
        if should_include_lessons:
            mod_entry["lessons"] = lessons_payload
        modules_payload.append(mod_entry)

    total_lessons_count = len(all_lessons)
    avg_lesson_seconds = (
        total_duration_seconds // total_lessons_count if total_lessons_count > 0 else 0
    )

    result: Dict[str, Any] = {
        "course_id": course.id,
        "title": course.title,
        "description": course.description,
        "instructor_name": course.instructor_name,
        "item_type": course.item_type or "course",
        "is_published": bool(course.is_published),
        "sales_page_url": _resolve_course_sales_url(db, course),
        "certificate": build_certificate_mcp_payload(course, db),
        "total_modules": len(modules),
        "total_lessons": total_lessons_count,
        "total_duration_seconds": total_duration_seconds,
        "total_duration_hours": round(total_duration_seconds / 3600, 2),
        "total_duration_formatted": _format_duration_human(total_duration_seconds),
        "avg_lesson_duration_seconds": avg_lesson_seconds,
        "avg_lesson_duration_formatted": _format_duration_human(avg_lesson_seconds),
        "rag_coverage": {
            "transcribed_lessons": transcribed_lessons,
            "summarized_lessons": summarized_lessons,
            "indexed_lessons": indexed_lessons,
            "total_chunks": total_chunks,
        },
        "modules": modules_payload,
    }
    if has_lesson_query:
        result["lesson_query"] = args.lesson_query.strip()
        result["matched_lessons_count"] = matched_lessons_count
    return result


async def tool_search_course_knowledge(args: SearchCourseKnowledgeInput, db: Session) -> Dict[str, Any]:
    """Executa busca semântica vetorial (RAG) na base de conhecimento dos cursos."""
    course_filter_info: Optional[Dict[str, Any]] = None
    if args.course_id is not None or (args.course_name and args.course_name.strip()):
        course = _resolve_course_by_id_or_name(db, args.course_id, args.course_name, require_one=True)
        permitted_course_ids = [course.id]
        course_filter_info = {"course_id": course.id, "title": course.title}
    else:
        rows = db.query(Course.id).filter(Course.is_published == True).all()
        permitted_course_ids = [row[0] for row in rows]

    chunks = await search_rag_chunks(
        db=db,
        query_text=args.query.strip(),
        permitted_course_ids=permitted_course_ids,
        limit=args.top_k,
        min_similarity=args.min_similarity,
        enable_multi_query=args.enable_multi_query,
    )

    results = []
    for item in chunks:
        entry: Dict[str, Any] = {
            "chunk_id": item.get("chunk_id"),
            "chunk_type": item.get("chunk_type", "transcript"),
            "similarity": round(float(item.get("similarity") or 0.0), 4),
            "course_id": item.get("course_id"),
            "course_title": item.get("course_title"),
            "module_id": item.get("module_id"),
            "module_title": item.get("module_title"),
            "lesson_id": item.get("lesson_id"),
            "lesson_title": item.get("lesson_title"),
            "lesson_url": _build_lesson_url(item.get("course_id"), item.get("lesson_id")),
            "start_time_seconds": item.get("start_time_seconds"),
            "end_time_seconds": item.get("end_time_seconds"),
            "content": item.get("content"),
        }
        if item.get("question_text") is not None:
            entry["question_text"] = item.get("question_text")
        if item.get("answer_text") is not None:
            entry["answer_text"] = item.get("answer_text")
        results.append(entry)

    return {
        "query": args.query.strip(),
        "course_filter": course_filter_info,
        "total_results": len(results),
        "results": results,
    }


def tool_get_lesson_knowledge(args: GetLessonKnowledgeInput, db: Session) -> Dict[str, Any]:
    """Retorna resumo, pontos-chave, capítulos, P&R e transcrição completa de uma aula."""
    lesson = db.query(Lesson).filter(Lesson.id == args.lesson_id).first()
    if not lesson:
        raise ValueError(f"Aula ID {args.lesson_id} não encontrada.")

    module = db.query(Module).filter(Module.id == lesson.module_id).first()
    course = db.query(Course).filter(Course.id == module.course_id).first() if module else None
    transcription = db.query(LessonTranscription).filter(LessonTranscription.lesson_id == lesson.id).first()
    videos = (
        db.query(LessonVideo)
        .filter(LessonVideo.lesson_id == lesson.id)
        .order_by(LessonVideo.order_index.asc(), LessonVideo.id.asc())
        .all()
    )
    attachments = (
        db.query(LessonAttachment)
        .filter(LessonAttachment.lesson_id == lesson.id)
        .order_by(LessonAttachment.id.asc())
        .all()
    )

    dur_sec = _compute_lesson_duration_seconds(lesson, videos, transcription)
    raw_transcript = (transcription.full_transcript if transcription else None) or ""
    if not raw_transcript.strip() and (lesson.content_type == "text") and (lesson.text_content or "").strip():
        raw_transcript = lesson.text_content.strip()

    has_transcript = bool(raw_transcript.strip())
    summary_markdown = (transcription.summary_markdown if transcription else None) or None
    has_summary = bool(summary_markdown and summary_markdown.strip())

    qa_pairs: List[Dict[str, Any]] = []
    if args.include_qa_pairs:
        qa_rows = (
            db.query(AiKnowledgeChunk)
            .filter(
                AiKnowledgeChunk.lesson_id == lesson.id,
                AiKnowledgeChunk.chunk_type == "qa_pair",
            )
            .order_by(AiKnowledgeChunk.chunk_index.asc(), AiKnowledgeChunk.id.asc())
            .all()
        )
        qa_pairs = [
            {
                "question": row.question_text,
                "answer": row.answer_text,
                "start_time_seconds": row.start_time_seconds,
                "end_time_seconds": row.end_time_seconds,
            }
            for row in qa_rows
        ]

    chunks_cnt, latest_chunk_at = (
        db.query(func.count(AiKnowledgeChunk.id), func.max(AiKnowledgeChunk.updated_at))
        .filter(AiKnowledgeChunk.lesson_id == lesson.id)
        .first()
        or (0, None)
    )
    rag_info = compute_lesson_rag_status(videos, transcription, int(chunks_cnt or 0), latest_chunk_at)
    main_parts = get_ordered_main_language_parts(videos)
    parts_count = len(main_parts) if main_parts else 1

    parts_payload: Optional[List[Dict[str, Any]]] = None
    if len(main_parts) > 1:
        parts_payload = []
        for idx, vid in enumerate(main_parts, start=1):
            part_dur_sec = int(round(_parse_duration_str_to_seconds(vid.duration)))
            part_summary_data: Dict[str, Any] = {}
            if vid.summary_data_json:
                try:
                    loaded = json.loads(vid.summary_data_json)
                    if isinstance(loaded, dict):
                        part_summary_data = loaded
                except Exception:
                    part_summary_data = {}
            raw_takeaways = part_summary_data.get("key_takeaways")
            raw_chapters = part_summary_data.get("chapters")
            part_obj: Dict[str, Any] = {
                "part_number": idx,
                "video_id": vid.id,
                "title": vid.title or f"Parte {idx}",
                "duration_seconds": part_dur_sec,
                "duration_formatted": _format_duration_human(part_dur_sec),
                "is_transcribed": bool(vid.is_transcribed),
                "summary_markdown": part_summary_data.get("summary_markdown") or None,
                "key_takeaways": raw_takeaways if isinstance(raw_takeaways, list) else [],
                "chapters": raw_chapters if isinstance(raw_chapters, list) else [],
            }
            if args.include_transcript:
                part_obj["transcript"] = vid.transcript_text or None
            parts_payload.append(part_obj)

    lesson_result: Dict[str, Any] = {
        "course_id": course.id if course else None,
        "course_title": course.title if course else None,
        "module_id": module.id if module else None,
        "module_title": module.title if module else None,
        "lesson_id": lesson.id,
        "lesson_title": lesson.title,
        "lesson_url": _build_lesson_url(course.id if course else None, lesson.id),
        "description": lesson.description,
        "content_type": lesson.content_type or "video",
        "duration_seconds": dur_sec,
        "duration_formatted": _format_duration_human(dur_sec),
        "parts_count": parts_count,
        "rag_status": rag_info["rag_status"],
        "indexed_parts_count": rag_info["indexed_parts_count"],
        "has_transcript": has_transcript,
        "has_summary": has_summary,
        "summary_markdown": summary_markdown,
        "key_takeaways": _parse_json_safe(transcription.key_takeaways if transcription else None, []),
        "chapters": _parse_json_safe(transcription.chapters if transcription else None, []),
        "full_transcript": (
            raw_transcript if (args.include_transcript and parts_payload is None) else None
        ),
        "qa_pairs": qa_pairs if args.include_qa_pairs else None,
        "attachments": [
            {
                "id": att.id,
                "title": att.title,
                "description": att.description,
                "file_type": att.file_type,
            }
            for att in attachments
        ],
    }
    if parts_payload is not None:
        lesson_result["parts"] = parts_payload
    return lesson_result


def tool_get_student_course_access(args: GetStudentCourseAccessInput, db: Session) -> Dict[str, Any]:
    """Lista cursos acessíveis, expirados e bloqueados de um aluno com links de venda."""
    student = _resolve_student(
        db,
        args.student_id,
        str(args.student_email) if args.student_email else None,
    )

    user_courses = db.query(UserCourse).filter(UserCourse.user_id == student.id).all()
    uc_by_course_id: Dict[int, UserCourse] = {uc.course_id: uc for uc in user_courses}

    catalog_query = db.query(Course)
    if not args.include_unpublished:
        catalog_query = catalog_query.filter(Course.is_published == True)
    catalog_courses = catalog_query.order_by(Course.order_index.asc(), Course.id.desc()).all()

    all_course_ids = list({c.id for c in catalog_courses} | set(uc_by_course_id.keys()))
    upsell_url_map = _get_upsell_url_map(db, all_course_ids)

    # Garante que cursos matriculados (mesmo não publicados) também sejam avaliados
    catalog_by_id = {c.id: c for c in catalog_courses}
    missing_enrolled_ids = [cid for cid in uc_by_course_id if cid not in catalog_by_id]
    if missing_enrolled_ids:
        for extra_course in db.query(Course).filter(Course.id.in_(missing_enrolled_ids)).all():
            catalog_by_id[extra_course.id] = extra_course
            catalog_courses.append(extra_course)

    accessible_courses: List[Dict[str, Any]] = []
    expired_courses: List[Dict[str, Any]] = []
    locked_courses: List[Dict[str, Any]] = []

    for course in catalog_courses:
        sales_url = _resolve_course_sales_url(db, course, upsell_url_map)
        uc = uc_by_course_id.get(course.id)
        if uc is not None:
            entry = {
                "course_id": course.id,
                "title": course.title,
                "description": course.description,
                "item_type": course.item_type or "course",
                "access_duration": uc.access_duration or "lifetime",
                "expires_at": uc.expires_at.isoformat() if uc.expires_at else None,
                "sales_page_url": sales_url,
            }
            if is_user_course_active(uc):
                accessible_courses.append(entry)
            else:
                expired_courses.append(entry)
        else:
            locked_courses.append({
                "course_id": course.id,
                "title": course.title,
                "description": course.description,
                "item_type": course.item_type or "course",
                "sales_page_url": sales_url,
            })

    checked_course: Optional[Dict[str, Any]] = None
    if args.course_id is not None or (args.course_name and args.course_name.strip()):
        try:
            target = _resolve_course_by_id_or_name(db, args.course_id, args.course_name, require_one=True)
            target_sales_url = _resolve_course_sales_url(db, target, upsell_url_map)
            uc = uc_by_course_id.get(target.id)
            if uc is None:
                checked_status = "not_enrolled"
                has_access = False
            elif is_user_course_active(uc):
                checked_status = "active"
                has_access = True
            else:
                checked_status = "expired"
                has_access = False

            checked_course = {
                "found": True,
                "course_id": target.id,
                "course_title": target.title,
                "description": target.description,
                "item_type": target.item_type or "course",
                "has_access": has_access,
                "status": checked_status,
                "access_duration": uc.access_duration if uc else None,
                "expires_at": uc.expires_at.isoformat() if (uc and uc.expires_at) else None,
                "sales_page_url": target_sales_url,
            }
        except ValueError:
            checked_course = {
                "found": False,
                "query": args.course_name.strip() if args.course_name else str(args.course_id),
                "has_access": False,
                "status": "course_not_found",
                "sales_page_url": None,
            }

    return {
        "student": {
            "id": student.id,
            "name": student.name,
            "email": student.email,
            "is_active": bool(student.is_active),
            "ai_tutor_active": bool(student.ai_tutor_active),
            "ai_tutor_expires_at": student.ai_tutor_expires_at.isoformat() if student.ai_tutor_expires_at else None,
        },
        "accessible_count": len(accessible_courses),
        "expired_count": len(expired_courses),
        "locked_count": len(locked_courses),
        "checked_course": checked_course,
        "accessible_courses": accessible_courses,
        "expired_courses": expired_courses,
        "locked_courses": locked_courses,
    }


# ==============================================================================
# Registro e Dispatcher das Tools MCP Tier 2
# ==============================================================================

_TIER2_REGISTRY = {
    "get_course_curriculum": (GetCourseCurriculumInput, tool_get_course_curriculum),
    "search_course_knowledge": (SearchCourseKnowledgeInput, tool_search_course_knowledge),
    "get_lesson_knowledge": (GetLessonKnowledgeInput, tool_get_lesson_knowledge),
    "get_student_course_access": (GetStudentCourseAccessInput, tool_get_student_course_access),
}

MCP_TIER2_TOOL_NAMES = frozenset(_TIER2_REGISTRY.keys())

MCP_TIER2_TOOLS_METADATA: List[Dict[str, Any]] = [
    {
        "name": "get_course_curriculum",
        "description": "Retorna um resumo enxuto do curso (descrição, totais de módulos/aulas, duração real total e média por aula, bloco de certificado e lista de módulos com module_number). Busca sem acento. Para informar a duração/horas do curso, use sempre total_duration_formatted (soma real das aulas). Só mencione certificate.hours_on_certificate se o usuário perguntar especificamente sobre certificado. Use lesson_query para filtrar aulas por tema (ex: 'marte') ou module_id/module_ids para listar aulas de módulos específicos (já retorna lesson_number, order_index e lesson_url).",
        "inputSchema": GetCourseCurriculumInput.model_json_schema(),
        "annotations": {"readOnlyHint": True, "destructiveHint": False},
    },
    {
        "name": "search_course_knowledge",
        "description": "Busca semântica vetorial (RAG) na base de conhecimento das aulas indexadas (transcrições e P&R), retornando trechos relevantes com curso, módulo, aula, minutagem e similaridade. Aceita course_name sem acento.",
        "inputSchema": SearchCourseKnowledgeInput.model_json_schema(),
        "annotations": {"readOnlyHint": True, "destructiveHint": False},
    },
    {
        "name": "get_lesson_knowledge",
        "description": "Obtém o conhecimento detalhado de uma aula específica (resumo em Markdown, pontos-chave, capítulos com minutagem, pares de P&R, anexos e status RAG). Quando a aula tiver múltiplas partes, retorna o array 'parts' dividido por parte (part_number, title, duration, is_transcribed, resumo e transcrição por parte). Por padrão include_transcript=false para economizar tokens.",
        "inputSchema": GetLessonKnowledgeInput.model_json_schema(),
        "annotations": {"readOnlyHint": True, "destructiveHint": False},
    },
    {
        "name": "get_student_course_access",
        "description": "Verifica quais cursos um aluno possui acesso ativo, quais expiraram e quais não possui (já incluindo o resumo/descrição e o link de venda/checkout de cada curso para oferta automática). Aceita course_name sem acento.",
        "inputSchema": GetStudentCourseAccessInput.model_json_schema(),
        "annotations": {"readOnlyHint": True, "destructiveHint": False},
    },
]


async def execute_mcp_tier2_tool(
    tool_name: str,
    arguments: Optional[Dict[str, Any]],
    db: Session,
) -> Dict[str, Any]:
    """Valida os argumentos pelo schema Pydantic e executa a tool Tier 2 (sync ou async)."""
    entry = _TIER2_REGISTRY.get(tool_name)
    if not entry:
        raise ValueError(f"Ferramenta MCP Tier 2 desconhecida: '{tool_name}'.")

    schema_cls, handler = entry
    parsed_args = schema_cls.model_validate(arguments or {})
    logger.debug(f"[MCP Tier 2] Executando tool '{tool_name}'")
    result = handler(parsed_args, db)
    if inspect.isawaitable(result):
        return await result
    return result
