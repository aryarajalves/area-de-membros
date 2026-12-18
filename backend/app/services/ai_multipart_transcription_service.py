import os
import json
import asyncio
import tempfile
import shutil
import httpx
from datetime import datetime, timezone
from typing import Optional, Dict, Any, List
from sqlalchemy.orm import Session
from fastapi import HTTPException, status

from app.core.logger import logger
from app.core.database import SessionLocal
from app.models.course import Lesson, LessonVideo, LessonTranscription
from app.services.ai_transcription_service import (
    ai_transcription_service,
    get_openai_api_key,
    resolve_local_video_path,
    _get_audio_duration_seconds,
    set_transcription_progress,
    clear_transcription_progress,
)


def _parse_duration_str_to_seconds(duration_str: Optional[str]) -> float:
    """Converte string de duração ('25:59', '01:10:00' ou '25') para segundos."""
    if not duration_str:
        return 0.0
    s = str(duration_str).strip()
    if ":" in s:
        parts = s.split(":")
        try:
            if len(parts) == 3:
                return float(int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2]))
            if len(parts) == 2:
                return float(int(parts[0]) * 60 + float(parts[1]))
        except Exception:
            return 0.0
    try:
        return float(s) * 60.0
    except Exception:
        return 0.0


def _format_seconds_to_duration_str(seconds: float) -> str:
    """Formata duração em segundos para MM:SS (ou HH:MM:SS quando >= 1 hora)."""
    if not seconds or seconds <= 0:
        return ""
    total_sec = int(round(seconds))
    mins, secs = divmod(total_sec, 60)
    hours, mins = divmod(mins, 60)
    if hours > 0:
        return f"{hours:02d}:{mins:02d}:{secs:02d}"
    return f"{mins:02d}:{secs:02d}"


def _compact_whisper_segments(
    segments: Optional[List[Dict[str, Any]]],
    part_index: int,
) -> List[Dict[str, Any]]:
    """Extrai estrutura enxuta de timestamps do Whisper para persistência no cache da parte."""
    compacted: List[Dict[str, Any]] = []
    if not segments or not isinstance(segments, list):
        return compacted
    for seg in segments:
        if not isinstance(seg, dict):
            continue
        text = str(seg.get("text") or "").strip()
        if not text:
            continue
        try:
            start = round(float(seg.get("start") or 0.0), 2)
        except (TypeError, ValueError):
            start = 0.0
        try:
            end = round(float(seg.get("end") or start), 2)
        except (TypeError, ValueError):
            end = start
        compacted.append({
            "start": start,
            "end": max(start, end),
            "text": text,
            "part_index": part_index,
        })
    return compacted


def _extract_cached_part_data(vid: LessonVideo) -> Dict[str, Any]:
    """
    Inspeciona o cache salvo da parte no PostgreSQL.
    Considera o cache completo somente quando há texto válido, capítulos salvos
    e timestamps (segments) do Whisper persistidos em summary_data_json.
    """
    parsed: Dict[str, Any] = {}
    if vid.summary_data_json:
        try:
            loaded = json.loads(vid.summary_data_json)
            if isinstance(loaded, dict):
                parsed = loaded
        except Exception:
            parsed = {}

    raw_chapters = parsed.get("chapters")
    cached_chapters = raw_chapters if isinstance(raw_chapters, list) else []

    raw_segments = parsed.get("segments")
    cached_segments = raw_segments if isinstance(raw_segments, list) else []

    try:
        dur_from_json = float(parsed.get("audio_duration_seconds") or 0.0)
    except (TypeError, ValueError):
        dur_from_json = 0.0
    cached_duration = dur_from_json if dur_from_json > 0 else _parse_duration_str_to_seconds(vid.duration)

    raw_translations = parsed.get("translations")
    cached_translations = raw_translations if isinstance(raw_translations, dict) else {}

    has_valid_transcript = bool(
        vid.transcript_text
        and vid.transcript_text.strip()
        and vid.transcribed_video_url == vid.video_url
    )
    has_saved_chapters = len(cached_chapters) > 0
    has_saved_segments = len(cached_segments) > 0
    has_complete_cache = has_valid_transcript and has_saved_chapters and has_saved_segments

    return {
        "parsed_summary": parsed,
        "cached_chapters": cached_chapters,
        "cached_segments": cached_segments,
        "cached_duration": cached_duration,
        "cached_translations": cached_translations,
        "has_valid_transcript": has_valid_transcript,
        "has_saved_chapters": has_saved_chapters,
        "has_saved_segments": has_saved_segments,
        "has_complete_cache": has_complete_cache,
    }


def _get_main_language_parts(lesson: Lesson) -> List[LessonVideo]:
    """Retorna os vídeos do idioma principal da aula (pt ou o primeiro disponível), ordenados."""
    if not lesson.videos:
        return []
    pt_parts = [v for v in lesson.videos if (v.language or "pt") == "pt"]
    if pt_parts:
        return sorted(pt_parts, key=lambda v: (v.order_index or 0, v.id or 0))
    first_lang = lesson.videos[0].language
    return sorted(
        [v for v in lesson.videos if v.language == first_lang],
        key=lambda v: (v.order_index or 0, v.id or 0),
    )


async def transcribe_single_video_part(
    video_source: str,
    lesson_id: int,
    part_num: int,
    total_parts: int,
) -> Dict[str, Any]:
    """Extrai o áudio e transcreve via Whisper uma única parte de vídeo."""
    temp_dir = tempfile.mkdtemp(prefix=f"transcribe_p{part_num}_")
    temp_audio_file = os.path.join(temp_dir, "audio.mp3")
    try:
        local_path = resolve_local_video_path(video_source)
        input_video = local_path if local_path else video_source
        if not local_path and not (video_source.startswith("http://") or video_source.startswith("https://")):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Parte {part_num}: URL de vídeo inválida para transcrição."
            )

        base_pct = int(((part_num - 1) / max(total_parts, 1)) * 75) + 5
        set_transcription_progress(
            lesson_id,
            base_pct,
            f"Extraindo áudio da Parte {part_num}/{total_parts}...",
            estimated_remaining_seconds=45 * (total_parts - part_num + 1),
        )
        await ai_transcription_service.extract_audio_from_video(input_video, temp_audio_file)
        duration_sec = await asyncio.to_thread(_get_audio_duration_seconds, temp_audio_file)

        set_transcription_progress(
            lesson_id,
            base_pct + 10,
            f"Transcrevendo fala da Parte {part_num}/{total_parts} com Whisper...",
            estimated_remaining_seconds=30 * (total_parts - part_num + 1),
        )
        whisper_res = await ai_transcription_service.transcribe_audio_whisper(
            temp_audio_file, lesson_id=lesson_id
        )
        text = whisper_res.get("text", "").strip() if isinstance(whisper_res, dict) else str(whisper_res).strip()
        segments = whisper_res.get("segments", []) if isinstance(whisper_res, dict) else []
        return {"text": text, "segments": segments, "duration_seconds": duration_sec or 0.0}
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


async def process_multipart_lesson_transcription(
    db: Session,
    lesson_id: int,
    user_id: Optional[int] = None,
    force_retranscribe: bool = False,
    target_video_id: Optional[int] = None,
) -> LessonTranscription:
    """
    Executa transcrição e resumo isolados por parte para aulas com 1 ou múltiplas partes.
    Quando target_video_id é informado, foca exclusivamente na parte selecionada.
    """
    lesson = db.query(Lesson).filter(Lesson.id == lesson_id).first()
    if not lesson:
        raise HTTPException(status_code=404, detail="Aula não encontrada.")

    parts = _get_main_language_parts(lesson)
    if not parts:
        # Fallback para aula legada sem registros em lesson_videos
        if not lesson.video_url:
            raise HTTPException(status_code=400, detail="Nenhum vídeo encontrado nesta aula para transcrever.")
        return await ai_transcription_service.process_lesson_transcription(
            db=db, lesson_id=lesson_id, video_source=lesson.video_url, user_id=user_id
        )

    transcription = db.query(LessonTranscription).filter(LessonTranscription.lesson_id == lesson_id).first()
    if not transcription:
        transcription = LessonTranscription(
            lesson_id=lesson_id,
            full_transcript="",
            status="processing",
            generated_by_user_id=user_id,
        )
        db.add(transcription)
    else:
        transcription.status = "processing"
        transcription.error_message = None
        if user_id:
            transcription.generated_by_user_id = user_id
    db.commit()
    db.refresh(transcription)

    try:
        try:
            usd_rate = float(os.getenv("OPENAI_USD_BRL_RATE", "5.50"))
        except Exception:
            usd_rate = 5.50

        total_parts = len(parts)
        part_sections: List[str] = []
        total_audio_seconds = 0.0
        total_prompt_tokens = 0
        total_completion_tokens = 0
        reused_count = 0
        last_ai_data: Optional[Dict[str, Any]] = None

        for idx, vid in enumerate(parts):
            part_num = idx + 1
            part_title = (
                vid.title
                if (vid.title and not vid.title.strip().lower().startswith("parte"))
                else f"{lesson.title} - Parte {part_num}"
            )
            is_targeted = (target_video_id is None) or (vid.id == target_video_id)
            cache_info = _extract_cached_part_data(vid)

            if not is_targeted:
                if vid.transcript_text:
                    part_sections.append(
                        f"=== Parte {part_num}: {vid.title or f'Parte {part_num}'} ===\n{vid.transcript_text.strip()}"
                        if total_parts > 1 else vid.transcript_text.strip()
                    )
                continue

            # Só reutiliza o cache sem chamar o Whisper quando já existem texto, capítulos e timestamps (segments) salvos
            should_skip_whisper = cache_info["has_complete_cache"] and (not force_retranscribe)

            if should_skip_whisper:
                logger.info(
                    f"[Transcrição Incremental] Aula {lesson_id} - Parte {part_num} possui cache completo "
                    f"({len(cache_info['cached_chapters'])} capítulos, {len(cache_info['cached_segments'])} segmentos). "
                    "Reaproveitando cache sem chamar Whisper."
                )
                part_text = vid.transcript_text.strip()
                part_segments = cache_info["cached_segments"]
                part_dur_sec = cache_info["cached_duration"]
                reused_count += 1
            else:
                if force_retranscribe:
                    reason_msg = "re-transcrição forçada pelo usuário"
                elif not cache_info["has_valid_transcript"]:
                    reason_msg = "texto ainda não transcrito ou vídeo alterado"
                elif not cache_info["has_saved_chapters"]:
                    reason_msg = "cache sem capítulos salvos"
                else:
                    reason_msg = "cache sem timestamps (segments) salvos"

                logger.info(
                    f"[Transcrição Incremental] Aula {lesson_id} - Transcrevendo Parte {part_num}/{total_parts} "
                    f"com Whisper ({reason_msg})..."
                )
                res = await transcribe_single_video_part(vid.video_url, lesson_id, part_num, total_parts)
                part_text = res["text"]
                part_dur_sec = _parse_duration_str_to_seconds(vid.duration)
                if res["duration_seconds"] > 0:
                    part_dur_sec = res["duration_seconds"]
                    formatted_dur = _format_seconds_to_duration_str(part_dur_sec)
                    if formatted_dur and not (vid.duration and vid.duration.strip()):
                        vid.duration = formatted_dur
                total_audio_seconds += part_dur_sec
                part_segments = _compact_whisper_segments(res["segments"], idx)

                vid.transcript_text = part_text
                vid.transcribed_video_url = vid.video_url
                db.commit()

            # Gera Resumo, Pontos-Chave, HTML e Capítulos (00:00 até duração da parte) EXCLUSIVOS desta parte
            need_part_summary = (not should_skip_whisper) or (not cache_info["has_saved_chapters"]) or (target_video_id == vid.id)
            if part_text and need_part_summary:
                set_transcription_progress(
                    lesson_id,
                    85,
                    f"Gerando resumo e capítulos exclusivos da Parte {part_num}...",
                    estimated_remaining_seconds=18,
                )
                ai_data = await ai_transcription_service.generate_summary_and_html(
                    transcript=part_text,
                    lesson_title=part_title,
                    segments=part_segments,
                    audio_duration_seconds=part_dur_sec if part_dur_sec > 0 else None,
                )
                p_tok = ai_data.get("prompt_tokens") or 0
                c_tok = ai_data.get("completion_tokens") or 0
                total_prompt_tokens += p_tok
                total_completion_tokens += c_tok
                p_whisper_usd = (part_dur_sec / 60.0) * 0.006 if part_dur_sec else 0.0
                p_gpt_usd = (p_tok * 0.15 / 1_000_000.0) + (c_tok * 0.60 / 1_000_000.0)
                p_total_usd = p_whisper_usd + p_gpt_usd

                part_chapters = ai_data.get("chapters") if isinstance(ai_data.get("chapters"), list) else []
                for ch in part_chapters:
                    if isinstance(ch, dict):
                        ch["part_index"] = idx

                preserved_translations = cache_info["cached_translations"] if should_skip_whisper else {}
                part_summary_payload = {
                    "summary_html": ai_data.get("summary_html", ""),
                    "summary_markdown": ai_data.get("summary_markdown", ""),
                    "key_takeaways": ai_data.get("key_takeaways") if isinstance(ai_data.get("key_takeaways"), list) else [],
                    "chapters": part_chapters,
                    "segments": part_segments,
                    "audio_duration_seconds": part_dur_sec or None,
                    "prompt_tokens": p_tok,
                    "completion_tokens": c_tok,
                    "estimated_cost_usd": round(p_total_usd, 6),
                    "estimated_cost_brl": round(p_total_usd * usd_rate, 4),
                    "translations": preserved_translations,
                }
                vid.summary_data_json = json.dumps(part_summary_payload, ensure_ascii=False)
                db.commit()
                logger.info(
                    f"[Transcrição Incremental] Aula {lesson_id} - Parte {part_num} salva no cache "
                    f"({len(part_chapters)} capítulos, {len(part_segments)} segmentos, duração={part_dur_sec:.1f}s)."
                )
                last_ai_data = part_summary_payload

            if part_text:
                if total_parts > 1:
                    part_sections.append(f"=== Parte {part_num}: {vid.title or f'Parte {part_num}'} ===\n{part_text}")
                else:
                    part_sections.append(part_text)

        # Reconstrói full_transcript consolidado com todas as partes transcritas para o Tutor IA 24h / AgentFlow
        all_part_sections: List[str] = []
        for idx, vid in enumerate(parts):
            if vid.transcript_text and vid.transcript_text.strip():
                p_num = idx + 1
                if total_parts > 1:
                    all_part_sections.append(f"=== Parte {p_num}: {vid.title or f'Parte {p_num}'} ===\n{vid.transcript_text.strip()}")
                else:
                    all_part_sections.append(vid.transcript_text.strip())

        full_transcript = "\n\n".join(all_part_sections or part_sections).strip()
        if not full_transcript:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Nenhuma fala audível foi detectada nos vídeos desta aula."
            )

        # Se nenhuma parte gerou last_ai_data nesta execução, garante ao menos um resumo base
        if not last_ai_data:
            first_with_summary = next((v for v in parts if v.summary_data_json), None)
            if first_with_summary:
                try:
                    last_ai_data = json.loads(first_with_summary.summary_data_json)
                except Exception:
                    last_ai_data = None
            if not last_ai_data:
                ai_data = await ai_transcription_service.generate_summary_and_html(
                    transcript=full_transcript,
                    lesson_title=lesson.title,
                    segments=[],
                    audio_duration_seconds=total_audio_seconds if total_audio_seconds > 0 else None,
                )
                total_prompt_tokens += ai_data.get("prompt_tokens") or 0
                total_completion_tokens += ai_data.get("completion_tokens") or 0
                last_ai_data = {
                    "summary_html": ai_data.get("summary_html", ""),
                    "summary_markdown": ai_data.get("summary_markdown", ""),
                    "key_takeaways": ai_data.get("key_takeaways") if isinstance(ai_data.get("key_takeaways"), list) else [],
                    "chapters": ai_data.get("chapters") if isinstance(ai_data.get("chapters"), list) else [],
                }

        whisper_cost_usd = (total_audio_seconds / 60.0) * 0.006 if total_audio_seconds else 0.0
        gpt_cost_usd = (total_prompt_tokens * 0.15 / 1_000_000.0) + (total_completion_tokens * 0.60 / 1_000_000.0)
        total_cost_usd = whisper_cost_usd + gpt_cost_usd

        # Mantém na linha principal LessonTranscription os dados da Parte 1 (se já tiver summary_data_json) ou de last_ai_data
        primary_summary = last_ai_data
        if parts[0].summary_data_json:
            try:
                primary_summary = json.loads(parts[0].summary_data_json)
            except Exception:
                primary_summary = last_ai_data

        transcription.full_transcript = full_transcript
        transcription.summary_html = primary_summary.get("summary_html", "")
        transcription.summary_markdown = primary_summary.get("summary_markdown", "")
        takeaways = primary_summary.get("key_takeaways", [])
        transcription.key_takeaways = json.dumps(takeaways, ensure_ascii=False) if isinstance(takeaways, list) else str(takeaways or "[]")
        chapters = primary_summary.get("chapters", [])
        transcription.chapters = json.dumps(chapters, ensure_ascii=False) if isinstance(chapters, list) else "[]"
        transcription.audio_duration_seconds = total_audio_seconds or transcription.audio_duration_seconds
        transcription.prompt_tokens = total_prompt_tokens or transcription.prompt_tokens
        transcription.completion_tokens = total_completion_tokens or transcription.completion_tokens
        if total_cost_usd > 0:
            transcription.estimated_cost_usd = round(total_cost_usd, 6)
            transcription.estimated_cost_brl = round(total_cost_usd * usd_rate, 4)
        transcription.translations_json = None
        transcription.status = "completed"
        transcription.error_message = None
        transcription.updated_at = datetime.now(timezone.utc)

        db.commit()
        db.refresh(transcription)
        clear_transcription_progress(lesson_id)
        return transcription
    except Exception as exc:
        clear_transcription_progress(lesson_id)
        raise exc


async def run_multipart_transcription_background_task(
    lesson_id: int,
    user_id: Optional[int] = None,
    force_retranscribe: bool = False,
    target_video_id: Optional[int] = None,
):
    """Task em segundo plano para transcrição incremental multi-partes."""
    db = SessionLocal()
    try:
        await process_multipart_lesson_transcription(
            db=db,
            lesson_id=lesson_id,
            user_id=user_id,
            force_retranscribe=force_retranscribe,
            target_video_id=target_video_id,
        )
        logger.info(f"[Background Transcription] Aula {lesson_id} (multi-partes) concluída com sucesso!")
    except Exception as e:
        logger.error(f"[Background Transcription] Erro na aula {lesson_id}: {e}")
        try:
            trans = db.query(LessonTranscription).filter(LessonTranscription.lesson_id == lesson_id).first()
            if trans and trans.status == "processing":
                trans.status = "failed"
                trans.error_message = getattr(e, "detail", None) or str(e)
                trans.updated_at = datetime.now(timezone.utc)
                db.commit()
        except Exception:
            db.rollback()
    finally:
        db.close()


async def translate_lesson_transcription(
    db: Session,
    lesson_id: int,
    target_language: str,
    target_language_label: Optional[str] = None,
    force_retranslate: bool = False,
) -> Dict[str, Any]:
    """
    Traduz os textos da transcrição (Resumo HTML/Markdown, Pontos-chave e Capítulos)
    para o idioma escolhido e salva em cache na coluna translations_json.
    """
    transcription = db.query(LessonTranscription).filter(LessonTranscription.lesson_id == lesson_id).first()
    if not transcription or transcription.status != "completed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A aula ainda não possui transcrição concluída para traduzir."
        )

    lang_code = (target_language or "pt").strip().lower()
    if lang_code == "pt":
        return {
            "summary_html": transcription.summary_html,
            "summary_markdown": transcription.summary_markdown,
            "key_takeaways": json.loads(transcription.key_takeaways or "[]"),
            "chapters": json.loads(transcription.chapters or "[]"),
            "full_transcript": transcription.full_transcript,
        }

    translations = {}
    if transcription.translations_json:
        try:
            translations = json.loads(transcription.translations_json)
        except Exception:
            translations = {}

    if lang_code in translations and not force_retranslate:
        logger.info(f"[Tradução Cache] Retornando tradução em '{lang_code}' do cache para aula {lesson_id}.")
        return translations[lang_code]

    api_key = get_openai_api_key()
    lang_name = target_language_label or lang_code
    base_takeaways = json.loads(transcription.key_takeaways or "[]")
    base_chapters = json.loads(transcription.chapters or "[]")

    prompt_payload = {
        "summary_markdown": transcription.summary_markdown or "",
        "summary_html": transcription.summary_html or "",
        "key_takeaways": base_takeaways,
        "chapters": base_chapters,
    }

    system_msg = (
        f"Você é um tradutor técnico e didático especialista. Traduza fielmente todo o conteúdo JSON abaixo "
        f"para o idioma '{lang_name}' (código: {lang_code}). "
        "Mantenha exatamente a mesma estrutura JSON, as tags HTML em 'summary_html', a formatação Markdown em 'summary_markdown' "
        "e os campos 'time', 'seconds' e 'part_index' de 'chapters' intactos, traduzindo apenas os textos (títulos, resumo e pontos-chave). "
        "Responda APENAS com um JSON válido."
    )

    async with httpx.AsyncClient(timeout=120.0) as client:
        resp = await client.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={
                "model": "gpt-4o-mini",
                "response_format": {"type": "json_object"},
                "temperature": 0.2,
                "messages": [
                    {"role": "system", "content": system_msg},
                    {"role": "user", "content": json.dumps(prompt_payload, ensure_ascii=False)},
                ],
            },
        )
        if resp.status_code != 200:
            raise HTTPException(status_code=502, detail=f"Erro na OpenAI ao traduzir textos: {resp.text}")
        data = resp.json()
        content_str = data["choices"][0]["message"]["content"]
        translated_obj = json.loads(content_str)

    # Traduz também a transcrição completa se houver (em blocos se necessário, aqui limite razoável)
    translated_obj["full_transcript"] = transcription.full_transcript

    translations[lang_code] = translated_obj
    transcription.translations_json = json.dumps(translations, ensure_ascii=False)
    transcription.updated_at = datetime.now(timezone.utc)
    db.commit()
    logger.info(f"[Tradução] Aula {lesson_id} traduzida com sucesso para '{lang_code}' e salva em cache.")
    return translated_obj
