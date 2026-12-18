from typing import Any, Dict, List
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.course import Course, Lesson, LessonTranscription, Module
from app.models.tutor_ia import AiKnowledgeChunk
from app.services.ai_rag_service import CURRENT_QA_GENERATOR_VERSION, time_to_seconds


def parse_lesson_duration_seconds(lesson: Any) -> int:
    """Extrai a duração total da aula em segundos (somando partes multi-vídeo quando existirem)."""
    if not lesson:
        return 0
    videos = getattr(lesson, "videos", None) or []
    parts_seconds = sum(time_to_seconds(str(v.duration)) for v in videos if getattr(v, "duration", None))
    if parts_seconds > 0:
        return parts_seconds
    dur = getattr(lesson, "duration", None)
    if dur:
        if str(dur).isdigit():
            return int(dur) * 60
        parsed_dur = time_to_seconds(str(dur))
        if parsed_dur > 0:
            return parsed_dur
    if getattr(lesson, "transcription", None) and lesson.transcription and getattr(lesson.transcription, "audio_duration_seconds", None):
        return int(lesson.transcription.audio_duration_seconds)
    return 0


def get_course_structure_metadata(
    db: Session,
    course_id: int,
    enrolled_course_ids: List[int]
) -> str:
    """
    Gera um relatório conciso com a quantidade de aulas e a carga horária
    (duração) de cada módulo, do curso atual e dos outros cursos da plataforma.
    Injetado no prompt para que o Tutor IA responda dúvidas de cronograma.
    """
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        return ""

    modules = db.query(Module).filter(Module.course_id == course_id).order_by(Module.order_index).all()
    lines = [f"Grade Estrutural e Carga Horária do Curso '{course.title}':"]

    total_course_seconds = 0
    total_course_lessons = 0

    for idx, mod in enumerate(modules, start=1):
        lessons = db.query(Lesson).filter(Lesson.module_id == mod.id).all()
        mod_lessons_count = len(lessons)
        mod_seconds = sum(parse_lesson_duration_seconds(l) for l in lessons)

        total_course_lessons += mod_lessons_count
        total_course_seconds += mod_seconds

        mod_time_str = f"{mod_seconds // 60} min" if mod_seconds < 3600 else f"{mod_seconds // 3600}h {(mod_seconds % 3600) // 60}min"
        lines.append(f"- Módulo {idx} ('{mod.title}'): {mod_lessons_count} aulas | Carga horária: {mod_time_str}")

    total_time_str = f"{total_course_seconds // 3600}h {(total_course_seconds % 3600) // 60}min" if total_course_seconds >= 3600 else f"{total_course_seconds // 60}min"
    lines.append(f"Total do Curso Atual: {len(modules)} módulos | {total_course_lessons} aulas | Duração Total: {total_time_str}")

    # Resumo dos outros cursos disponíveis
    other_courses = db.query(Course).filter(Course.id != course_id, Course.is_published == True).all()
    if other_courses:
        lines.append("\nOutros Cursos da Plataforma:")
        for oc in other_courses:
            oc_lessons = db.query(Lesson).join(Module).filter(Module.course_id == oc.id).all()
            oc_lessons_count = len(oc_lessons)
            oc_seconds = sum(parse_lesson_duration_seconds(l) for l in oc_lessons)
            oc_time_str = f"{oc_seconds // 3600}h {(oc_seconds % 3600) // 60}min" if oc_seconds >= 3600 else f"{oc_seconds // 60}min"
            status_matricula = "Aluno MATRICULADO" if oc.id in enrolled_course_ids else "NÃO ADQUIRIDO (disponível para venda)"
            lines.append(f"- '{oc.title}': {oc_lessons_count} aulas | {oc_time_str} | Status: {status_matricula}")

    return "\n".join(lines)


def get_knowledge_base_overview(db: Session) -> Dict[str, Any]:
    """Retorna dados de auditoria da Base de Conhecimento para o painel administrativo."""
    total_lessons = db.query(func.count(Lesson.id)).scalar() or 0
    total_transcriptions = db.query(func.count(LessonTranscription.id)).scalar() or 0
    
    # Aulas com ao menos 1 chunk
    indexed_lessons = db.query(func.count(func.distinct(AiKnowledgeChunk.lesson_id))).scalar() or 0
    total_chunks = db.query(func.count(AiKnowledgeChunk.id)).scalar() or 0
    total_tokens = db.query(func.sum(AiKnowledgeChunk.token_count)).scalar() or 0

    # Lista detalhada por aula
    lessons_data = []
    lessons = (
        db.query(Lesson, Module, Course, LessonTranscription)
        .join(Module, Lesson.module_id == Module.id)
        .join(Course, Module.course_id == Course.id)
        .outerjoin(LessonTranscription, Lesson.id == LessonTranscription.lesson_id)
        .order_by(Course.id, Module.order_index, Lesson.order_index)
        .all()
    )

    # Chunks contados por aula (totais e Q&A)
    chunk_counts = dict(
        db.query(AiKnowledgeChunk.lesson_id, func.count(AiKnowledgeChunk.id))
        .group_by(AiKnowledgeChunk.lesson_id)
        .all()
    )
    qa_counts = dict(
        db.query(AiKnowledgeChunk.lesson_id, func.count(AiKnowledgeChunk.id))
        .filter(AiKnowledgeChunk.chunk_type == "qa_pair")
        .group_by(AiKnowledgeChunk.lesson_id)
        .all()
    )
    qa_versions = dict(
        db.query(AiKnowledgeChunk.lesson_id, func.max(func.coalesce(AiKnowledgeChunk.qa_generator_version, 1)))
        .filter(AiKnowledgeChunk.chunk_type == "qa_pair")
        .group_by(AiKnowledgeChunk.lesson_id)
        .all()
    )
    outdated_qa_count = 0

    courses_map: Dict[int, Dict[str, Any]] = {}

    for l, m, c, trans in lessons:
        chunks_count = chunk_counts.get(l.id, 0)
        qa_count = qa_counts.get(l.id, 0)
        qa_ver = int(qa_versions.get(l.id, 0) or 0)
        transcript_len = len((trans.full_transcript if trans else "") or "")
        qa_outdated = bool(qa_count > 0 and qa_ver < CURRENT_QA_GENERATOR_VERSION and transcript_len > 9000)
        if qa_outdated:
            outdated_qa_count += 1
        dur = parse_lesson_duration_seconds(l)
        dur_str = f"{dur // 60:02d}:{dur % 60:02d}"

        lesson_item = {
            "lesson_id": l.id,
            "lesson_title": l.title,
            "module_id": m.id,
            "module_title": m.title,
            "course_id": c.id,
            "course_title": c.title,
            "duration_str": dur_str,
            "has_transcription": bool(trans and trans.full_transcript),
            "chunks_count": chunks_count,
            "qa_count": qa_count,
            "qa_outdated": qa_outdated,
            "is_indexed": chunks_count > 0
        }
        lessons_data.append(lesson_item)

        # Agrupamento da árvore hierárquica (Curso > Módulos > Aulas)
        if c.id not in courses_map:
            courses_map[c.id] = {
                "course_id": c.id,
                "course_title": c.title,
                "course_thumbnail_url": getattr(c, "thumbnail_url", None),
                "total_lessons": 0,
                "indexed_lessons": 0,
                "total_chunks": 0,
                "modules_map": {}
            }
        c_entry = courses_map[c.id]
        c_entry["total_lessons"] += 1
        if chunks_count > 0:
            c_entry["indexed_lessons"] += 1
        c_entry["total_chunks"] += chunks_count

        if m.id not in c_entry["modules_map"]:
            c_entry["modules_map"][m.id] = {
                "module_id": m.id,
                "module_title": m.title,
                "order_index": getattr(m, "order_index", 0) or 0,
                "total_lessons": 0,
                "indexed_lessons": 0,
                "lessons": []
            }
        m_entry = c_entry["modules_map"][m.id]
        m_entry["total_lessons"] += 1
        if chunks_count > 0:
            m_entry["indexed_lessons"] += 1
        m_entry["lessons"].append(lesson_item)

    # Formata a lista da árvore ordenada
    tree = []
    for c_id, c_data in courses_map.items():
        mods = list(c_data["modules_map"].values())
        mods.sort(key=lambda x: x["order_index"])
        tree.append({
            "course_id": c_data["course_id"],
            "course_title": c_data["course_title"],
            "course_thumbnail_url": c_data["course_thumbnail_url"],
            "total_lessons": c_data["total_lessons"],
            "indexed_lessons": c_data["indexed_lessons"],
            "total_chunks": c_data["total_chunks"],
            "modules": mods
        })

    return {
        "metrics": {
            "total_lessons": total_lessons,
            "total_transcriptions": total_transcriptions,
            "indexed_lessons": indexed_lessons,
            "pending_indexing": max(0, total_transcriptions - indexed_lessons),
            "total_chunks": total_chunks,
            "total_tokens": total_tokens,
            "outdated_qa_count": outdated_qa_count,
        },
        "lessons": lessons_data,
        "tree": tree
    }
