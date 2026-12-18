"""
Serviço de Auditoria Rápida de Aulas do Curso para o Super Admin.
Identifica vídeos não otimizados, aulas sem descrição IA, sem capítulos IA, sem thumbnail ou com títulos brutos.
"""
import os
import re
import json
from typing import Optional, Tuple
from concurrent.futures import ThreadPoolExecutor
from sqlalchemy.orm import joinedload

from app.core.config import settings
from app.services.storage import get_s3_client


def is_bad_or_raw_lesson_title(
    title: Optional[str],
    import_identifier: Optional[str] = None,
    has_description: bool = False
) -> bool:
    """
    Identifica se o título da aula ainda é um nome bruto de arquivo, UUID/hash ou genérico
    que não foi aprimorado pela IA.
    """
    t = (title or "").strip()
    if len(t) < 8:
        return True

    # 1. UUID ou Hash hexadecimal longo (ex: 2a8bcc96-3336-462f-a0a0-cacde04f86b9)
    if re.match(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$", t):
        return True
    if re.match(r"^[0-9a-fA-F_-]{16,}$", t):
        return True

    # 2. Contém extensão de arquivo de vídeo ou prefixos brutos de câmera/upload
    if re.search(r"\.(mp4|mov|mkv|webm|avi)$", t, re.IGNORECASE):
        return True
    if re.search(r"(^vid_|^img_|^mvi_|whatsapp video|screen recording|_1080p|_720p)", t, re.IGNORECASE):
        return True
    if "_" in t and " " not in t:
        return True

    # 3. Título genérico demais (ex: "Aula 1", "Aula 02", "Vídeo 1", "Sem título")
    if re.match(r"^(aula|video|vídeo|lesson|parte|modulo|módulo|sem t[íi]tulo)\s*[-#:]?\s*\d*$", t, re.IGNORECASE):
        return True

    # 4. Igual ao nome bruto de importação e ainda sem descrição pedagógica
    if import_identifier and not has_description:
        raw_base = os.path.splitext(os.path.basename(import_identifier))[0].strip().lower()
        raw_clean = re.sub(r"^[\d\s._-]+", "", raw_base).strip()
        t_clean = re.sub(r"^[\d\s._-]+", "", t.lower()).strip()
        if raw_clean and t_clean == raw_clean and ":" not in t and len(t) < 28:
            return True

    return False


def check_video_unoptimized_fast(
    video_url: Optional[str],
    extract_s3_key_fn,
    active_optimizations: set,
    optimization_progress: dict,
    video_head_cache: dict,
    lock
) -> Tuple[bool, float, str]:
    """
    Retorna (unoptimized_video, size_mb, format_str) com cache em memória para auditoria rápida do curso.
    """
    if not video_url:
        return False, 0.0, ""

    clean_url = video_url.split("?")[0]
    ext = (os.path.splitext(clean_url)[1].lower().lstrip(".") or "mp4").upper()

    # Formatos brutos (.MOV, .MKV, .WEBM, .AVI) nunca estão em MP4 FastStart otimizado
    if ext in ("MOV", "MKV", "AVI", "WEBM"):
        s3_key = extract_s3_key_fn(video_url)
        cached = video_head_cache.get(s3_key) if s3_key else None
        if cached and cached.get("is_optimized"):
            return False, cached.get("size_mb", 0.0), "MP4"
        return True, (cached.get("size_mb", 0.0) if cached else 0.0), ext

    s3_key = extract_s3_key_fn(video_url)
    if not s3_key:
        return False, 0.0, ext

    with lock:
        if s3_key in active_optimizations:
            return True, 0.0, ext
        prog = optimization_progress.get(s3_key)
        if prog and prog.get("stage") == "completed":
            return False, prog.get("optimized_size_mb", 0.0), "MP4"

    cached = video_head_cache.get(s3_key)
    if cached is not None:
        return not cached["is_optimized"], cached["size_mb"], cached["format"]

    s3 = get_s3_client()
    bucket = settings.B2_BUCKET_NAME
    if s3 and bucket:
        try:
            head = s3.head_object(Bucket=bucket, Key=s3_key)
            size_mb = round(int(head.get("ContentLength", 0)) / (1024 * 1024), 2)
            metadata = head.get("Metadata", {}) or {}
            is_opt = metadata.get("zv-optimized") == "1"
            fmt = "MP4" if is_opt else ext
            video_head_cache[s3_key] = {
                "is_optimized": is_opt,
                "size_mb": size_mb,
                "format": fmt
            }
            return not is_opt, size_mb, fmt
        except Exception:
            pass

    return False, 0.0, ext


def get_ordered_main_language_parts(videos) -> list:
    """Retorna os vídeos do idioma principal da aula (pt ou o primeiro disponível), ordenados."""
    if not videos:
        return []
    pt_parts = [v for v in videos if (getattr(v, "language", None) or "pt") == "pt"]
    if pt_parts:
        return sorted(pt_parts, key=lambda v: (v.order_index or 0, v.id or 0))
    first_lang = getattr(videos[0], "language", None)
    return sorted(
        [v for v in videos if getattr(v, "language", None) == first_lang],
        key=lambda v: (v.order_index or 0, v.id or 0),
    )


def video_has_exact_timestamps(video) -> bool:
    """Verifica se um LessonVideo já possui segments reais do Whisper salvos em summary_data_json."""
    raw = getattr(video, "summary_data_json", None)
    if not raw:
        return False
    try:
        data = json.loads(raw) if isinstance(raw, str) else raw
        segs = data.get("segments") if isinstance(data, dict) else None
        return isinstance(segs, list) and len(segs) > 0
    except Exception:
        return False


def compute_lesson_timestamp_status(videos) -> dict:
    """Indica se a aula ainda usa minutagem antiga (sem segments reais do Whisper em todas as partes)."""
    vlist = list(videos or [])
    if not vlist:
        return {"missing_exact_timestamps": True, "exact_ts_parts_count": 0, "exact_ts_covered_parts": 0}
    covered = sum(1 for v in vlist if video_has_exact_timestamps(v))
    return {
        "missing_exact_timestamps": covered < len(vlist),
        "exact_ts_parts_count": len(vlist),
        "exact_ts_covered_parts": covered,
    }


def is_mindmap_attachment(att) -> bool:
    """Identifica se um anexo da aula é um Mapa Mental interativo (HTML)."""
    if not att:
        return False
    ftype = (getattr(att, "file_type", None) or "").lower()
    furl = (getattr(att, "file_url", None) or "").lower().split("?")[0]
    title = (getattr(att, "title", None) or "").lower()
    return ftype == "html" or furl.endswith(".html") or "mapa mental" in title


def compute_lesson_mindmap_status(videos, attachments) -> dict:
    """Calcula se uma aula (ou TODAS as suas partes) já possui Mapa Mental gerado."""
    mindmaps = [a for a in (attachments or []) if is_mindmap_attachment(a)]
    vlist = sorted(list(videos or []), key=lambda v: (getattr(v, "order_index", 0) or 0, getattr(v, "id", 0) or 0))
    parts_count = len(vlist)

    if parts_count <= 1:
        covered = 1 if mindmaps else 0
        return {
            "has_mindmap": bool(mindmaps),
            "missing_mindmap": not bool(mindmaps),
            "mindmap_parts_count": parts_count or 1,
            "mindmap_covered_parts": covered,
        }

    covered_ids = {getattr(a, "video_id", None) for a in mindmaps if getattr(a, "video_id", None) is not None}
    has_legacy_null = any(getattr(a, "video_id", None) is None for a in mindmaps)
    first_vid_id = getattr(vlist[0], "id", None)
    covered_parts = sum(
        1 for v in vlist
        if v.id in covered_ids or (has_legacy_null and v.id == first_vid_id)
    )
    return {
        "has_mindmap": covered_parts >= parts_count,
        "missing_mindmap": covered_parts < parts_count,
        "mindmap_parts_count": parts_count,
        "mindmap_covered_parts": covered_parts,
    }


def compute_lesson_rag_status(videos, transcription, chunks_cnt: int, latest_chunk_at=None) -> dict:
    """Calcula o status detalhado de indexação RAG considerando aulas com múltiplas partes."""
    main_parts = get_ordered_main_language_parts(videos)
    parts_count = len(main_parts) if main_parts else 1

    if chunks_cnt <= 0:
        return {
            "rag_status": "missing",
            "rag_indexed": False,
            "missing_rag": True,
            "parts_count": parts_count,
            "indexed_parts_count": 0,
        }

    if len(main_parts) <= 1:
        return {
            "rag_status": "indexed",
            "rag_indexed": True,
            "missing_rag": False,
            "parts_count": 1,
            "indexed_parts_count": 1,
        }

    transcribed_parts = sum(1 for v in main_parts if getattr(v, "is_transcribed", False))
    if transcribed_parts < len(main_parts):
        return {
            "rag_status": "partial",
            "rag_indexed": False,
            "missing_rag": True,
            "parts_count": len(main_parts),
            "indexed_parts_count": transcribed_parts,
        }

    # Verifica se os chunks do RAG foram gerados antes da última atualização da transcrição consolidada
    if latest_chunk_at and transcription and getattr(transcription, "updated_at", None):
        c_ts = latest_chunk_at.replace(tzinfo=None) if getattr(latest_chunk_at, "tzinfo", None) else latest_chunk_at
        t_ts = (
            transcription.updated_at.replace(tzinfo=None)
            if getattr(transcription.updated_at, "tzinfo", None)
            else transcription.updated_at
        )
        if (t_ts - c_ts).total_seconds() > 2:
            return {
                "rag_status": "partial",
                "rag_indexed": False,
                "missing_rag": True,
                "parts_count": len(main_parts),
                "indexed_parts_count": max(1, transcribed_parts - 1),
            }

    return {
        "rag_status": "indexed",
        "rag_indexed": True,
        "missing_rag": False,
        "parts_count": len(main_parts),
        "indexed_parts_count": len(main_parts),
    }


def run_course_superadmin_audit(course_id: int, db, check_video_fn) -> dict:
    """
    Audita todas as aulas de um curso exclusivamente para o Super Admin.
    """
    from sqlalchemy import func
    from app.models.course import Module, Lesson
    from app.models.tutor_ia import AiKnowledgeChunk

    modules = (
        db.query(Module)
        .filter(Module.course_id == course_id)
        .options(
            joinedload(Module.lessons).joinedload(Lesson.transcription),
            joinedload(Module.lessons).joinedload(Lesson.videos),
            joinedload(Module.lessons).joinedload(Lesson.attachments),
        )
        .order_by(Module.order_index.asc(), Module.id.asc())
        .all()
    )

    all_lessons = []
    for mod in modules:
        for lesson in (mod.lessons or []):
            all_lessons.append((mod.id, lesson))

    video_urls_to_check = {}
    for _, lesson in all_lessons:
        v_url = lesson.video_url
        if not v_url and lesson.videos:
            v_url = lesson.videos[0].video_url
        if v_url and (lesson.content_type or "video") == "video":
            video_urls_to_check[lesson.id] = v_url

    video_results = {}
    if video_urls_to_check:
        with ThreadPoolExecutor(max_workers=8) as executor:
            future_map = {
                executor.submit(check_video_fn, url): lid
                for lid, url in video_urls_to_check.items()
            }
            for fut, lid in future_map.items():
                try:
                    video_results[lid] = fut.result()
                except Exception:
                    video_results[lid] = (False, 0.0, "")

    lesson_ids = [lesson.id for _, lesson in all_lessons]
    rag_stats_by_lesson = {}
    if lesson_ids:
        rag_rows = (
            db.query(
                AiKnowledgeChunk.lesson_id,
                func.count(AiKnowledgeChunk.id),
                func.max(AiKnowledgeChunk.updated_at),
            )
            .filter(AiKnowledgeChunk.lesson_id.in_(lesson_ids))
            .group_by(AiKnowledgeChunk.lesson_id)
            .all()
        )
        rag_stats_by_lesson = {lid: (int(cnt), max_dt) for lid, cnt, max_dt in rag_rows}

    lessons_audit = {}
    counts = {
        "total_lessons": len(all_lessons),
        "any_issue": 0,
        "unoptimized_video": 0,
        "missing_description": 0,
        "missing_chapters": 0,
        "missing_thumbnail": 0,
        "bad_title": 0,
        "missing_rag": 0,
        "missing_mindmap": 0,
        "missing_exact_timestamps": 0,
    }

    for mod_id, lesson in all_lessons:
        is_video_lesson = (lesson.content_type or "video") == "video"
        unopt_video, size_mb, fmt = video_results.get(lesson.id, (False, 0.0, ""))

        desc_text = (lesson.description or "").strip()
        missing_description = len(desc_text) < 25
        missing_thumbnail = not bool((lesson.thumbnail_url or "").strip())

        tr = lesson.transcription
        has_valid_chapters = False
        if tr and tr.status in ("ready", "completed") and tr.chapters:
            try:
                parsed_ch = json.loads(tr.chapters) if isinstance(tr.chapters, str) else tr.chapters
                if isinstance(parsed_ch, list) and len(parsed_ch) > 0:
                    has_valid_chapters = True
            except Exception:
                has_valid_chapters = False
        missing_chapters = is_video_lesson and not has_valid_chapters

        bad_title = is_bad_or_raw_lesson_title(
            title=lesson.title,
            import_identifier=lesson.import_identifier,
            has_description=not missing_description
        )

        rag_chunks_count, latest_chunk_at = rag_stats_by_lesson.get(lesson.id, (0, None))
        rag_info = compute_lesson_rag_status(lesson.videos, tr, rag_chunks_count, latest_chunk_at)
        missing_rag = rag_info["missing_rag"]

        mm_info = compute_lesson_mindmap_status(lesson.videos, getattr(lesson, "attachments", None))
        missing_mindmap = is_video_lesson and mm_info["missing_mindmap"]

        ts_info = compute_lesson_timestamp_status(lesson.videos)
        missing_exact_timestamps = is_video_lesson and ts_info["missing_exact_timestamps"]

        any_issue = any([
            unopt_video,
            missing_description,
            missing_chapters,
            missing_thumbnail,
            bad_title
        ])

        if any_issue:
            counts["any_issue"] += 1
        if unopt_video:
            counts["unoptimized_video"] += 1
        if missing_description:
            counts["missing_description"] += 1
        if missing_chapters:
            counts["missing_chapters"] += 1
        if missing_thumbnail:
            counts["missing_thumbnail"] += 1
        if bad_title:
            counts["bad_title"] += 1
        if missing_rag:
            counts["missing_rag"] += 1
        if missing_mindmap:
            counts["missing_mindmap"] += 1
        if missing_exact_timestamps:
            counts["missing_exact_timestamps"] += 1

        lessons_audit[str(lesson.id)] = {
            "lesson_id": lesson.id,
            "module_id": mod_id,
            "unoptimized_video": unopt_video,
            "missing_description": missing_description,
            "missing_chapters": missing_chapters,
            "missing_thumbnail": missing_thumbnail,
            "bad_title": bad_title,
            "missing_rag": missing_rag,
            "missing_mindmap": missing_mindmap,
            "missing_exact_timestamps": missing_exact_timestamps,
            "exact_ts_parts_count": ts_info["exact_ts_parts_count"],
            "exact_ts_covered_parts": ts_info["exact_ts_covered_parts"],
            "mindmap_parts_count": mm_info["mindmap_parts_count"],
            "mindmap_covered_parts": mm_info["mindmap_covered_parts"],
            "rag_status": rag_info["rag_status"],
            "rag_chunks_count": rag_chunks_count,
            "parts_count": rag_info["parts_count"],
            "indexed_parts_count": rag_info["indexed_parts_count"],
            "any_issue": any_issue,
            "size_mb": size_mb,
            "format": fmt
        }

    return {
        "course_id": course_id,
        "counts": counts,
        "lessons": lessons_audit
    }
