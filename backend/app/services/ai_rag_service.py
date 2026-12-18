import math
import json
import re
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, timezone
import httpx
from sqlalchemy.orm import Session
from sqlalchemy import desc, func

from app.core.logger import logger
from app.core.config import settings
from app.models.course import Course, Module, Lesson, LessonVideo, LessonTranscription, UserCourse
from app.models.tutor_ia import AiKnowledgeChunk
from app.services.ai_transcription_service import get_openai_api_key

EMBEDDINGS_ENDPOINT = "https://api.openai.com/v1/embeddings"
EMBEDDING_MODEL = "text-embedding-3-small"


def normalize_vector(v: List[float]) -> List[float]:
    """Normaliza um vetor para norma L2 unitária."""
    norm = math.sqrt(sum(x * x for x in v))
    if norm == 0.0:
        return v
    return [round(x / norm, 6) for x in v]


def dot_product(v1: List[float], v2: List[float]) -> float:
    """Calcula o produto escalar entre dois vetores normalizados (similaridade de cosseno)."""
    return sum(x * y for x, y in zip(v1, v2))


def time_to_seconds(time_str: str) -> int:
    """Converte 'MM:SS' ou 'HH:MM:SS' em segundos."""
    try:
        parts = [int(p) for p in time_str.strip().split(":")]
        if len(parts) == 2:
            return parts[0] * 60 + parts[1]
        elif len(parts) == 3:
            return parts[0] * 3600 + parts[1] * 60 + parts[2]
    except Exception:
        pass
    return 0


def seconds_to_time(seconds: Optional[int]) -> str:
    """Converte segundos em 'MM:SS'."""
    if not seconds:
        return "00:00"
    m = seconds // 60
    s = seconds % 60
    return f"{m:02d}:{s:02d}"


async def generate_embeddings_batch(texts: List[str]) -> List[List[float]]:
    """
    Gera embeddings para uma lista de textos utilizando a API OpenAI text-embedding-3-small.
    Em fallback ou testes sem chave, gera vetores normalizados com segurança.
    """
    if not texts:
        return []

    try:
        api_key = get_openai_api_key()
    except Exception as e:
        logger.warning(f"[RAG VETORIAL] API Key da OpenAI não encontrada ({e}). Usando fallback mock.")
        return [normalize_vector([float((hash(t) + i) % 100) for i in range(64)]) for t in texts]

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": EMBEDDING_MODEL,
        "input": texts
    }

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            res = await client.post(EMBEDDINGS_ENDPOINT, headers=headers, json=payload)
            if res.status_code != 200:
                logger.error(f"[RAG VETORIAL] Erro na API de embeddings OpenAI ({res.status_code}): {res.text}")
                # Fallback em caso de erro da API
                return [normalize_vector([float((hash(t) + i) % 100) for i in range(64)]) for t in texts]

            data = res.json()
            raw_embeddings = [item["embedding"] for item in data.get("data", [])]
            return [normalize_vector(emb) for emb in raw_embeddings]
    except Exception as err:
        logger.error(f"[RAG VETORIAL] Falha ao conectar na API de embeddings: {err}")
        return [normalize_vector([float((hash(t) + i) % 100) for i in range(64)]) for t in texts]


def _parse_duration_str_seconds(duration_str: Optional[str]) -> Optional[int]:
    """Converte 'MM:SS' ou 'HH:MM:SS' em segundos (> 0) ou retorna None."""
    if not duration_str or not str(duration_str).strip():
        return None
    sec = time_to_seconds(str(duration_str).strip())
    return sec if sec > 0 else None


def split_segments_into_chunks(
    segments: List[Dict[str, Any]],
    chunk_size_words: int = 150,
    duration_seconds: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """
    Agrupa segmentos reais do Whisper (com 'start' e opcionalmente 'end') em blocos RAG,
    preservando o segundo exato de início e fim de cada trecho falado.
    """
    valid = [
        s for s in (segments or [])
        if isinstance(s, dict) and str(s.get("text") or "").strip()
    ]
    if not valid:
        return []

    chunks: List[Dict[str, Any]] = []
    cur_texts: List[str] = []
    cur_words = 0
    cur_start: Optional[float] = None
    cur_end: float = 0.0

    for i, seg in enumerate(valid):
        txt = str(seg.get("text") or "").strip()
        try:
            s_start = max(0.0, float(seg.get("start") or 0.0))
        except (TypeError, ValueError):
            s_start = cur_end
        if seg.get("end") is not None:
            try:
                s_end = max(s_start, float(seg.get("end") or s_start))
            except (TypeError, ValueError):
                s_end = s_start
        elif i + 1 < len(valid):
            try:
                s_end = max(s_start, float(valid[i + 1].get("start") or s_start))
            except (TypeError, ValueError):
                s_end = s_start + 3.0
        else:
            s_end = float(duration_seconds) if (duration_seconds and duration_seconds > 0) else (s_start + 4.0)

        w_count = len(txt.split())
        if cur_start is None:
            cur_start = s_start
        cur_texts.append(txt)
        cur_words += w_count
        cur_end = max(cur_end, s_end)

        if cur_words >= chunk_size_words or i == len(valid) - 1:
            start_sec = int(cur_start)
            end_sec = max(start_sec, int(round(cur_end)))
            if duration_seconds and duration_seconds > 0:
                start_sec = min(start_sec, duration_seconds)
                end_sec = min(end_sec, duration_seconds)
            chunks.append({
                "content": " ".join(cur_texts),
                "start_time_seconds": start_sec,
                "end_time_seconds": max(start_sec, end_sec),
                "token_count": cur_words,
                "exact_timestamps": True,
            })
            cur_texts = []
            cur_words = 0
            cur_start = None
            cur_end = 0.0

    return chunks


def split_text_into_chunks(
    text: str,
    chapters: List[Dict[str, Any]],
    chunk_size_words: int = 150,
    overlap_words: int = 30,
    duration_seconds: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """
    Divide a transcrição em blocos respeitando pontuação e associando
    a minutagem aproximada com base nos capítulos da aula.
    """
    if not text:
        return []

    words = text.split()
    total_words = len(words)
    if total_words == 0:
        return []

    # Mapa de minutagens por capítulo se houver
    parsed_chapters = []
    for c in chapters:
        time_str = c.get("time", "00:00")
        sec = time_to_seconds(time_str)
        parsed_chapters.append({"sec": sec, "title": c.get("title", "")})
    parsed_chapters.sort(key=lambda x: x["sec"])

    chunks = []
    i = 0
    step = max(1, chunk_size_words - overlap_words)

    while i < total_words:
        chunk_words = words[i:i + chunk_size_words]
        chunk_text = " ".join(chunk_words)

        # Estima proporção do tempo com base no progresso das palavras
        start_ratio = i / total_words
        end_ratio = min(1.0, (i + len(chunk_words)) / total_words)

        # Se houver capítulos, pega o capítulo que melhor coincide com a proporção
        start_sec = 0
        end_sec = 0
        if parsed_chapters:
            max_sec = parsed_chapters[-1]["sec"] if parsed_chapters[-1]["sec"] > 0 else (duration_seconds or 600)
            if duration_seconds and duration_seconds > 0:
                max_sec = min(max_sec, duration_seconds)
            start_sec = int(start_ratio * max_sec)
            end_sec = int(end_ratio * max_sec)
        else:
            fallback_sec = duration_seconds if (duration_seconds and duration_seconds > 0) else 300
            start_sec = int(start_ratio * fallback_sec)
            end_sec = int(end_ratio * fallback_sec)
        if duration_seconds and duration_seconds > 0:
            start_sec = min(start_sec, duration_seconds)
            end_sec = min(end_sec, duration_seconds)

        chunks.append({
            "content": chunk_text,
            "start_time_seconds": start_sec,
            "end_time_seconds": max(start_sec, end_sec),
            "token_count": len(chunk_words)
        })

        i += step
        if i + overlap_words >= total_words and i < total_words:
            # Pega as palavras finais
            rest = words[i:]
            if rest:
                chunks.append({
                    "content": " ".join(rest),
                    "start_time_seconds": int((i / total_words) * (start_sec or 300)),
                    "end_time_seconds": end_sec,
                    "token_count": len(rest)
                })
            break

    return chunks


CURRENT_QA_GENERATOR_VERSION = 2


def sample_transcript_for_qa(transcript: str, max_chars: int = 9000) -> str:
    """
    Seleciona trechos distribuídos (início, meio e fim) da transcrição para que
    as perguntas frequentes cubram a aula inteira sem exceder o limite de tokens.
    """
    clean = (transcript or "").strip()
    if len(clean) <= max_chars:
        return clean

    part_len = max_chars // 3
    start_part = clean[:part_len]
    mid_center = len(clean) // 2
    mid_start = max(part_len, mid_center - (part_len // 2))
    mid_part = clean[mid_start:mid_start + part_len]
    end_part = clean[-part_len:]

    return (
        f"[INÍCIO DA AULA]\n{start_part}\n\n"
        f"[MEIO DA AULA]\n{mid_part}\n\n"
        f"[FINAL DA AULA]\n{end_part}"
    )


async def generate_lesson_qa_pairs(
    transcript: str,
    lesson_title: str,
    course_title: str,
    duration_seconds: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """
    Gera 5 perguntas e respostas pedagógicas frequentes baseadas no conteúdo da aula.
    Retorna lista de dicts com question, answer, start_time_seconds e end_time_seconds.
    """
    if not transcript or len(transcript.strip()) < 40:
        return []

    try:
        api_key = get_openai_api_key()
    except Exception as e:
        logger.warning(f"[RAG Q&A] Sem chave OpenAI configurada ({e}). Usando mock pedagógico.")
        return [
            {
                "question": f"O que é ensinado na aula '{lesson_title}' do curso '{course_title}'?",
                "answer": f"Nesta aula, o instrutor aborda os conceitos fundamentais de {lesson_title}, demonstrando aplicações práticas e exemplos explicativos.",
                "start_time_seconds": 0,
                "end_time_seconds": 120
            },
            {
                "question": f"Quais os pontos principais discutidos em {lesson_title}?",
                "answer": f"Os pontos principais envolvem as diretrizes teóricas e práticas de {lesson_title} apresentadas ao longo do vídeo.",
                "start_time_seconds": 60,
                "end_time_seconds": 180
            },
            {
                "question": f"Como aplicar o conteúdo de {lesson_title} na prática?",
                "answer": f"O professor orienta seguir o passo a passo demonstrado na aula para obter resultados consistentes.",
                "start_time_seconds": 120,
                "end_time_seconds": 240
            },
            {
                "question": f"Existe algum exemplo prático apresentado na aula {lesson_title}?",
                "answer": f"Sim, o instrutor utiliza exemplos concretos para facilitar a compreensão dos alunos.",
                "start_time_seconds": 150,
                "end_time_seconds": 270
            },
            {
                "question": f"Qual a conclusão ou resumo da aula {lesson_title}?",
                "answer": f"A aula conclui reforçando os princípios abordados e preparando o aluno para as próximas etapas.",
                "start_time_seconds": 180,
                "end_time_seconds": 300
            }
        ]

    sampled_transcript = sample_transcript_for_qa(transcript, max_chars=9000)
    max_dur_hint = (
        f"\nDuração máxima do vídeo: {seconds_to_time(duration_seconds)} ({duration_seconds} segundos). "
        f"NUNCA retorne start_time_seconds ou end_time_seconds maior que {duration_seconds}."
        if (duration_seconds and duration_seconds > 0)
        else ""
    )

    prompt = f"""Você é um especialista pedagógico em aprendizado online e RAG vetorial.
Com base estritamente na transcrição da aula abaixo (cobrindo início, meio e fim do vídeo), elabore exatamente 5 perguntas frequentes que os alunos fariam sobre essa aula, junto com a resposta completa, precisa e fundamentada.

Curso: {course_title}
Aula: {lesson_title}{max_dur_hint}

Transcrição da Aula:
{sampled_transcript}

Responda OBRIGATORIAMENTE em JSON válido com a seguinte estrutura:
[
  {{
    "question": "Pergunta clara e natural que o aluno digitaria no chat?",
    "answer": "Resposta completa e didática baseada no conteúdo da aula.",
    "start_time_seconds": 0,
    "end_time_seconds": {min(60, duration_seconds) if (duration_seconds and duration_seconds > 0) else 60}
  }}
]
Apenas o array JSON com as 5 perguntas, sem nenhum texto introdutório ou markdown extra."""

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": "gpt-4o-mini",
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.3
    }

    try:
        async with httpx.AsyncClient(timeout=35.0) as client:
            res = await client.post("https://api.openai.com/v1/chat/completions", headers=headers, json=payload)
            if res.status_code == 200:
                data = res.json()
                raw = data["choices"][0]["message"]["content"].strip()
                if "```json" in raw:
                    raw = raw.split("```json")[1].split("```")[0].strip()
                elif "```" in raw:
                    raw = raw.split("```")[1].split("```")[0].strip()
                parsed = json.loads(raw)
                if isinstance(parsed, dict) and "questions" in parsed:
                    parsed = parsed["questions"]
                if isinstance(parsed, list):
                    return parsed[:5]
    except Exception as err:
        logger.warning(f"[RAG Q&A] Falha na chamada da OpenAI ({err}). Continuando sem Q&A sintético.")
    return []


async def decompose_user_query(message: str) -> List[str]:
    """
    Analisa a mensagem do usuário. Se contiver mais de uma pergunta ou intenção,
    decompõe em sub-perguntas individuais e específicas.
    Se for apenas uma pergunta, retorna [message.strip()].
    """
    cleaned = message.strip()
    if not cleaned:
        return []

    q_marks = cleaned.count("?")
    has_connectors = bool(re.search(r'\b(e|além disso|também|outra dúvida|segunda dúvida)\b', cleaned, re.IGNORECASE))
    if q_marks <= 1 and not (len(cleaned) > 100 and has_connectors):
        return [cleaned]

    try:
        api_key = get_openai_api_key()
    except Exception:
        if q_marks > 1:
            parts = [p.strip() + "?" for p in cleaned.split("?") if p.strip()]
            return parts[:4]
        return [cleaned]

    prompt = f"""Analise a seguinte mensagem enviada por um aluno e determine se ela contém 1 única dúvida ou 2 ou mais perguntas/tópicos distintos.
Se for apenas 1 pergunta, retorne ela mesma.
Se contiver 2 ou mais perguntas distintas, extraia cada uma de forma independente e clara.

Mensagem do aluno:
"{cleaned}"

Responda OBRIGATORIAMENTE em JSON no formato:
{{"queries": ["pergunta 1", "pergunta 2"]}}"""

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": "gpt-4o-mini",
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.0,
        "response_format": {"type": "json_object"}
    }

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            res = await client.post("https://api.openai.com/v1/chat/completions", headers=headers, json=payload)
            if res.status_code == 200:
                data = res.json()
                raw = json.loads(data["choices"][0]["message"]["content"])
                queries = raw.get("queries", [])
                if isinstance(queries, list) and len(queries) > 0:
                    return [q.strip() for q in queries if q.strip()][:5]
    except Exception as err:
        logger.warning(f"[RAG MULTI-QUERY] Falha na decomposição via OpenAI: {err}")

    if q_marks > 1:
        parts = [p.strip() + "?" for p in cleaned.split("?") if p.strip()]
        return parts[:4]
    return [cleaned]


async def index_lesson_rag(db: Session, lesson_id: int) -> Dict[str, Any]:
    """
    Indexa uma aula individual no RAG vetorial:
    1. Lê a transcrição e capítulos.
    2. Divide em blocos com timestamps.
    3. Gera embeddings com a OpenAI.
    4. Remove chunks antigos e salva os novos em ai_knowledge_chunks.
    """
    lesson = db.query(Lesson).filter(Lesson.id == lesson_id).first()
    if not lesson:
        return {"status": "error", "message": "Aula não encontrada"}

    module = db.query(Module).filter(Module.id == lesson.module_id).first()
    course = db.query(Course).filter(Course.id == module.course_id).first() if module else None
    if not module or not course:
        return {"status": "error", "message": "Módulo ou Curso não encontrado"}

    videos = (
        db.query(LessonVideo)
        .filter(LessonVideo.lesson_id == lesson_id)
        .order_by(LessonVideo.order_index.asc(), LessonVideo.id.asc())
        .all()
    )
    trans = db.query(LessonTranscription).filter(LessonTranscription.lesson_id == lesson_id).first()
    parts_to_index = []
    if len(videos) > 1:
        for idx_v, v in enumerate(videos):
            v_text = (v.transcript_text or "").strip()
            if not v_text:
                continue
            v_chapters = []
            v_segments = []
            if v.summary_data_json:
                try:
                    v_sum = json.loads(v.summary_data_json) if isinstance(v.summary_data_json, str) else v.summary_data_json
                    v_chapters = v_sum.get("chapters") or []
                    v_segments = v_sum.get("segments") or []
                except Exception:
                    v_chapters = []
                    v_segments = []
            v_label = v.title.strip() if v.title and v.title.strip() else f"Parte {idx_v + 1}"
            v_dur_sec = _parse_duration_str_seconds(getattr(v, "duration", None))
            parts_to_index.append({
                "video_id": v.id,
                "label": v_label,
                "transcript": v_text,
                "chapters": v_chapters,
                "segments": v_segments,
                "duration_seconds": v_dur_sec,
            })
    if not parts_to_index:
        if not trans or not trans.full_transcript:
            return {"status": "error", "message": "Aula não possui transcrição disponível para indexação"}
        chapters = []
        ch_raw = getattr(trans, "chapters", None) or getattr(trans, "chapters_json", None)
        if ch_raw:
            try:
                chapters = json.loads(ch_raw) if isinstance(ch_raw, str) else ch_raw
            except Exception:
                chapters = []
        first_dur = _parse_duration_str_seconds(getattr(videos[0], "duration", None)) if videos else None
        if not first_dur:
            first_dur = _parse_duration_str_seconds(getattr(lesson, "duration", None))
        parts_to_index.append({
            "video_id": videos[0].id if videos else None,
            "label": lesson.title,
            "transcript": trans.full_transcript,
            "chapters": chapters,
            "duration_seconds": first_dur,
        })

    # Remove chunks anteriores daquela aula
    db.query(AiKnowledgeChunk).filter(AiKnowledgeChunk.lesson_id == lesson_id).delete(synchronize_session=False)

    saved_count = 0
    total_transcript_chunks = 0
    qa_count = 0
    now = datetime.now(timezone.utc)
    for part in parts_to_index:
        part_dur = part.get("duration_seconds")
        part_segments = part.get("segments") or []
        raw_chunks = (
            split_segments_into_chunks(part_segments, duration_seconds=part_dur)
            if part_segments
            else split_text_into_chunks(part["transcript"], part["chapters"], duration_seconds=part_dur)
        )
        if not raw_chunks:
            continue
        texts_to_embed = [
            f"Curso: {course.title} | Módulo: {module.title} | Aula: {lesson.title} ({part['label']})\n{c['content']}"
            for c in raw_chunks
        ]
        embeddings = await generate_embeddings_batch(texts_to_embed)
        for idx, (c, emb) in enumerate(zip(raw_chunks, embeddings)):
            s_sec = min(int(c["start_time_seconds"] or 0), part_dur) if (part_dur and part_dur > 0) else c["start_time_seconds"]
            e_sec = min(int(c["end_time_seconds"] or 0), part_dur) if (part_dur and part_dur > 0) else c["end_time_seconds"]
            chunk_data = {
                "course_id": course.id,
                "module_id": module.id,
                "lesson_id": lesson.id,
                "video_id": part["video_id"],
                "chunk_index": saved_count,
                "chunk_type": "transcript",
                "content": c["content"],
                "start_time_seconds": s_sec,
                "end_time_seconds": max(s_sec or 0, e_sec or 0),
                "embedding_json": json.dumps(emb),
                "token_count": c["token_count"],
                "created_at": now,
                "updated_at": now
            }
            if hasattr(AiKnowledgeChunk, "embedding"):
                chunk_data["embedding"] = emb
            db.add(AiKnowledgeChunk(**chunk_data))
            saved_count += 1
            total_transcript_chunks += 1

        try:
            qa_pairs = await generate_lesson_qa_pairs(
                transcript=part["transcript"],
                lesson_title=part["label"],
                course_title=course.title,
                duration_seconds=part_dur,
            )
            if qa_pairs:
                qa_texts_to_embed = [
                    f"Curso: {course.title} | Módulo: {module.title} | Aula: {lesson.title} ({part['label']})\nPergunta: {qa['question']}\nResposta: {qa['answer']}"
                    for qa in qa_pairs
                ]
                qa_embeddings = await generate_embeddings_batch(qa_texts_to_embed)
                for qa, emb in zip(qa_pairs, qa_embeddings):
                    qa_content = f"Pergunta: {qa['question']}\nResposta: {qa['answer']}"
                    qa_s = max(0, int(qa.get("start_time_seconds") or 0))
                    qa_e = max(qa_s, int(qa.get("end_time_seconds") or 0))
                    if part_dur and part_dur > 0:
                        qa_s = min(qa_s, part_dur)
                        qa_e = min(qa_e, part_dur)
                    qa_data = {
                        "course_id": course.id,
                        "module_id": module.id,
                        "lesson_id": lesson.id,
                        "video_id": part["video_id"],
                        "chunk_index": saved_count,
                        "chunk_type": "qa_pair",
                        "question_text": qa["question"],
                        "answer_text": qa["answer"],
                        "content": qa_content,
                        "start_time_seconds": qa_s,
                        "end_time_seconds": qa_e,
                        "embedding_json": json.dumps(emb),
                        "token_count": len(qa_content.split()),
                        "qa_generator_version": CURRENT_QA_GENERATOR_VERSION,
                        "created_at": now,
                        "updated_at": now
                    }
                    if hasattr(AiKnowledgeChunk, "embedding"):
                        qa_data["embedding"] = emb
                    db.add(AiKnowledgeChunk(**qa_data))
                    saved_count += 1
                    qa_count += 1
        except Exception as e_qa:
            logger.warning(f"[RAG Q&A] Falha ao processar Q&A na aula {lesson.id} (video_id={part['video_id']}): {e_qa}")

    if saved_count == 0:
        return {"status": "warning", "message": "Nenhum fragmento extraído da transcrição", "chunks_count": 0}

    db.commit()
    logger.info(f"[RAG VETORIAL] Aula {lesson.id} ('{lesson.title}') indexada com {saved_count} chunks ({qa_count} Q&A, {len(parts_to_index)} parte(s)).")
    return {
        "status": "success",
        "lesson_id": lesson.id,
        "lesson_title": lesson.title,
        "chunks_count": saved_count,
        "transcript_chunks_count": total_transcript_chunks,
        "qa_count": qa_count
    }


async def generate_and_save_lesson_qa(db: Session, lesson_id: int) -> Dict[str, Any]:
    """Gera exclusivamente os 5 pares de perguntas e respostas pedagógicas via IA para a aula."""
    lesson = db.query(Lesson).filter(Lesson.id == lesson_id).first()
    if not lesson:
        return {"status": "error", "message": f"Aula {lesson_id} não encontrada."}

    trans = db.query(LessonTranscription).filter(LessonTranscription.lesson_id == lesson_id).first()
    if not trans or not trans.full_transcript or len(trans.full_transcript.strip()) < 30:
        return {"status": "error", "message": "Aula não possui transcrição de áudio suficiente para gerar perguntas e respostas."}

    module = db.query(Module).filter(Module.id == lesson.module_id).first()
    course = db.query(Course).filter(Course.id == module.course_id).first() if module else None
    if not course or not module:
        return {"status": "error", "message": "Curso ou Módulo da aula não encontrado."}

    # 1. Remove pares de Q&A antigos para esta aula
    db.query(AiKnowledgeChunk).filter(
        AiKnowledgeChunk.lesson_id == lesson_id,
        AiKnowledgeChunk.chunk_type == "qa_pair"
    ).delete()
    db.commit()

    # 2. Obtém a contagem de chunks existentes para indexação sequencial
    existing_chunks_count = (
        db.query(func.count(AiKnowledgeChunk.id))
        .filter(AiKnowledgeChunk.lesson_id == lesson_id)
        .scalar() or 0
    )

    # 3. Gera os 5 pares sintéticos via IA
    qa_pairs = await generate_lesson_qa_pairs(
        transcript=trans.full_transcript,
        lesson_title=lesson.title,
        course_title=course.title
    )
    if not qa_pairs:
        return {"status": "error", "message": "Não foi possível gerar os pares de perguntas e respostas pedagógicas."}

    # 4. Gera embeddings vetoriais para os pares de Q&A
    qa_texts_to_embed = [
        f"Curso: {course.title} | Módulo: {module.title} | Aula: {lesson.title}\nPergunta: {qa['question']}\nResposta: {qa['answer']}"
        for qa in qa_pairs
    ]
    qa_embeddings = await generate_embeddings_batch(qa_texts_to_embed)

    now = datetime.utcnow()
    qa_count = 0
    for idx, (qa, emb) in enumerate(zip(qa_pairs, qa_embeddings), start=existing_chunks_count):
        qa_content = f"Pergunta: {qa['question']}\nResposta: {qa['answer']}"
        chunk_qa = AiKnowledgeChunk(
            course_id=course.id,
            module_id=module.id,
            lesson_id=lesson.id,
            chunk_index=idx,
            chunk_type="qa_pair",
            question_text=qa["question"],
            answer_text=qa["answer"],
            content=qa_content,
            start_time_seconds=qa.get("start_time_seconds", 0),
            end_time_seconds=qa.get("end_time_seconds", 0),
            embedding_json=json.dumps(emb),
            token_count=len(qa_content.split()),
            qa_generator_version=CURRENT_QA_GENERATOR_VERSION,
            created_at=now,
            updated_at=now
        )
        db.add(chunk_qa)
        qa_count += 1

    db.commit()
    logger.info(f"[RAG Q&A] Geradas {qa_count} perguntas e respostas para a aula {lesson.id} ('{lesson.title}').")

    return {
        "status": "success",
        "lesson_id": lesson.id,
        "lesson_title": lesson.title,
        "qa_count": qa_count,
        "message": f"{qa_count} perguntas e respostas pedagógicas geradas com sucesso para a aula!"
    }


async def update_and_reembed_qa_chunk(
    db: Session,
    chunk_id: int,
    question_text: str,
    answer_text: str,
) -> Dict[str, Any]:
    """Atualiza pergunta e resposta de um chunk Q&A e regenera o embedding no banco vetorial."""
    chunk = db.query(AiKnowledgeChunk).filter(AiKnowledgeChunk.id == chunk_id).first()
    if not chunk:
        return {"status": "not_found", "message": f"Fragmento {chunk_id} não encontrado."}

    if (getattr(chunk, "chunk_type", None) or "transcript") != "qa_pair":
        return {"status": "error", "message": "Apenas fragmentos do tipo Pergunta & Resposta (Q&A) podem ser editados por esta rota."}

    clean_q = (question_text or "").strip()
    clean_a = (answer_text or "").strip()
    if len(clean_q) < 3 or len(clean_a) < 3:
        return {"status": "error", "message": "Pergunta e resposta devem ter pelo menos 3 caracteres."}

    lesson = db.query(Lesson).filter(Lesson.id == chunk.lesson_id).first()
    module = db.query(Module).filter(Module.id == chunk.module_id).first()
    course = db.query(Course).filter(Course.id == chunk.course_id).first()

    course_title = course.title if course else "Curso"
    module_title = module.title if module else "Módulo"
    lesson_title = lesson.title if lesson else "Aula"

    text_to_embed = (
        f"Curso: {course_title} | Módulo: {module_title} | Aula: {lesson_title}\n"
        f"Pergunta: {clean_q}\nResposta: {clean_a}"
    )

    try:
        embeddings = await generate_embeddings_batch([text_to_embed])
    except Exception as exc:
        logger.error(f"[RAG Q&A] Erro ao gerar novo embedding para chunk {chunk_id}: {exc}")
        return {"status": "error", "message": "Falha ao gerar novo vetor de embedding na OpenAI. Tente novamente."}

    if not embeddings or not embeddings[0]:
        logger.error(f"[RAG Q&A] Embedding vazio retornado para chunk {chunk_id}.")
        return {"status": "error", "message": "Não foi possível gerar o vetor de embedding para este Q&A."}

    emb = embeddings[0]
    qa_content = f"Pergunta: {clean_q}\nResposta: {clean_a}"
    now = datetime.utcnow()

    chunk.question_text = clean_q
    chunk.answer_text = clean_a
    chunk.content = qa_content
    chunk.token_count = len(qa_content.split())
    chunk.embedding_json = json.dumps(emb)
    if hasattr(chunk, "embedding"):
        chunk.embedding = emb
    chunk.updated_at = now

    db.commit()
    db.refresh(chunk)

    logger.info(
        f"[RAG Q&A] Chunk Q&A {chunk.id} (aula {chunk.lesson_id}) atualizado e re-vetorizado com sucesso."
    )

    return {
        "status": "success",
        "message": "Pergunta e resposta atualizadas e re-indexadas no banco vetorial com sucesso!",
        "chunk": {
            "id": chunk.id,
            "chunk_index": chunk.chunk_index,
            "chunk_type": chunk.chunk_type or "qa_pair",
            "question_text": chunk.question_text,
            "answer_text": chunk.answer_text,
            "content": chunk.content,
            "start_time_seconds": chunk.start_time_seconds,
            "end_time_seconds": chunk.end_time_seconds,
            "start_time_str": seconds_to_time(chunk.start_time_seconds),
            "end_time_str": seconds_to_time(chunk.end_time_seconds),
            "token_count": chunk.token_count,
            "created_at": chunk.created_at.isoformat() if chunk.created_at else None,
        },
    }


async def batch_index_lessons_rag(db: Session, lesson_ids: List[int]) -> Dict[str, Any]:
    """Indexa uma lista específica de aulas no RAG vetorial sob demanda."""
    indexed_count = 0
    total_chunks = 0
    errors = []

    for lid in lesson_ids:
        try:
            res = await index_lesson_rag(db, lid)
            if res.get("status") == "success":
                indexed_count += 1
                total_chunks += res.get("chunks_count", 0)
            elif res.get("status") in ["warning", "error"]:
                errors.append(f"Aula {lid}: {res.get('message')}")
        except Exception as e:
            errors.append(f"Aula {lid}: {str(e)}")

    return {
        "requested_count": len(lesson_ids),
        "indexed_lessons": indexed_count,
        "total_chunks_saved": total_chunks,
        "errors": errors
    }


async def index_all_transcribed_lessons(db: Session) -> Dict[str, Any]:
    """Indexa todas as aulas que possuem transcrição no sistema em lote."""
    transcriptions = db.query(LessonTranscription).filter(
        LessonTranscription.full_transcript.isnot(None),
        LessonTranscription.full_transcript != ""
    ).all()

    total = len(transcriptions)
    indexed_count = 0
    total_chunks = 0
    errors = []

    for t in transcriptions:
        try:
            res = await index_lesson_rag(db, t.lesson_id)
            if res.get("status") == "success":
                indexed_count += 1
                total_chunks += res.get("chunks_count", 0)
        except Exception as e:
            errors.append(f"Aula {t.lesson_id}: {str(e)}")

    return {
        "total_transcribed": total,
        "indexed_lessons": indexed_count,
        "total_chunks_saved": total_chunks,
        "errors": errors
    }


async def search_rag_chunks(
    db: Session,
    query_text: str,
    permitted_course_ids: List[int],
    current_lesson_id: Optional[int] = None,
    current_video_id: Optional[int] = None,
    exclude_lesson_id: Optional[int] = None,
    limit: int = 4,
    min_similarity: float = 0.35,
    enable_multi_query: bool = True
) -> List[Dict[str, Any]]:
    """
    Busca semântica vetorial por similaridade de cosseno com suporte a Multi-Query (decomposição de perguntas).
    Retorna os fragmentos mais relevantes com minutagens, Q&A e referências.
    """
    if not permitted_course_ids or not query_text.strip():
        return []

    # Decomposição de perguntas caso o usuário pergunte múltiplos tópicos
    sub_queries = [query_text.strip()]
    if enable_multi_query:
        try:
            sub_queries = await decompose_user_query(query_text.strip())
        except Exception:
            sub_queries = [query_text.strip()]

    # Gera embeddings de todas as sub-queries em lote
    all_query_embeddings = await generate_embeddings_batch(sub_queries)
    if not all_query_embeddings:
        return []

    # Guarda o melhor score por chunk_id (deduplicação entre sub-queries)
    best_chunks_by_id: Dict[int, Dict[str, Any]] = {}
    use_pgvector = False

    # 1. Tenta busca vetorial nativa indexada no PostgreSQL via pgvector (HNSW)
    if getattr(settings, "PGVECTOR_ENABLED", True) and hasattr(AiKnowledgeChunk, "embedding"):
        try:
            bind = db.get_bind() if hasattr(db, "get_bind") else getattr(db, "bind", None)
            if bind and bind.dialect.name == "postgresql":
                for q_emb in all_query_embeddings:
                    sim_expr = 1 - AiKnowledgeChunk.embedding.cosine_distance(q_emb)
                    pgv_filters = [
                        AiKnowledgeChunk.course_id.in_(permitted_course_ids),
                        AiKnowledgeChunk.embedding.isnot(None),
                        sim_expr >= min_similarity,
                    ]
                    if current_lesson_id and current_video_id:
                        pgv_filters.append(AiKnowledgeChunk.lesson_id == current_lesson_id)
                        pgv_filters.append(AiKnowledgeChunk.video_id == current_video_id)
                    if exclude_lesson_id:
                        pgv_filters.append(AiKnowledgeChunk.lesson_id != exclude_lesson_id)
                    results = (
                        db.query(AiKnowledgeChunk, Lesson, Module, Course, sim_expr.label("similarity"))
                        .join(Lesson, AiKnowledgeChunk.lesson_id == Lesson.id)
                        .join(Module, AiKnowledgeChunk.module_id == Module.id)
                        .join(Course, AiKnowledgeChunk.course_id == Course.id)
                        .filter(*pgv_filters)
                        .order_by(AiKnowledgeChunk.embedding.cosine_distance(q_emb).asc())
                        .limit(limit * 2)
                        .all()
                    )
                    for chunk, lesson, module, course, sim in results:
                        curr_best = best_chunks_by_id.get(chunk.id)
                        if not curr_best or sim > curr_best["similarity"]:
                            best_chunks_by_id[chunk.id] = {
                                "chunk_id": chunk.id,
                                "chunk_type": getattr(chunk, "chunk_type", "transcript") or "transcript",
                                "question_text": getattr(chunk, "question_text", None),
                                "answer_text": getattr(chunk, "answer_text", None),
                                "lesson_id": lesson.id,
                                "video_id": getattr(chunk, "video_id", None),
                                "lesson_title": lesson.title,
                                "module_id": module.id,
                                "module_title": module.title,
                                "course_id": course.id,
                                "course_title": course.title,
                                "content": chunk.content,
                                "start_time_seconds": chunk.start_time_seconds,
                                "end_time_seconds": chunk.end_time_seconds,
                                "start_time_str": seconds_to_time(chunk.start_time_seconds),
                                "end_time_str": seconds_to_time(chunk.end_time_seconds),
                                "similarity": round(float(sim), 4),
                                "is_current_lesson": bool(current_lesson_id and lesson.id == current_lesson_id)
                            }
                use_pgvector = True
        except Exception as e_pgv:
            logger.debug(f"[PGVECTOR] Fallback para busca in-memory: {e_pgv}")
            use_pgvector = False

    # 2. Fallback in-memory para SQLite ou quando pgvector não estiver ativo
    if not use_pgvector:
        query = (
            db.query(AiKnowledgeChunk, Lesson, Module, Course)
            .join(Lesson, AiKnowledgeChunk.lesson_id == Lesson.id)
            .join(Module, AiKnowledgeChunk.module_id == Module.id)
            .join(Course, AiKnowledgeChunk.course_id == Course.id)
            .filter(AiKnowledgeChunk.course_id.in_(permitted_course_ids))
        )
        if current_lesson_id and current_video_id:
            query = query.filter(
                AiKnowledgeChunk.lesson_id == current_lesson_id,
                AiKnowledgeChunk.video_id == current_video_id,
            )
        if exclude_lesson_id:
            query = query.filter(AiKnowledgeChunk.lesson_id != exclude_lesson_id)
        candidates = query.all()
        for q_emb in all_query_embeddings:
            for chunk, lesson, module, course in candidates:
                try:
                    c_emb = json.loads(chunk.embedding_json)
                    sim = dot_product(q_emb, c_emb)
                    if sim >= min_similarity:
                        curr_best = best_chunks_by_id.get(chunk.id)
                        if not curr_best or sim > curr_best["similarity"]:
                            best_chunks_by_id[chunk.id] = {
                                "chunk_id": chunk.id,
                                "chunk_type": getattr(chunk, "chunk_type", "transcript") or "transcript",
                                "question_text": getattr(chunk, "question_text", None),
                                "answer_text": getattr(chunk, "answer_text", None),
                                "lesson_id": lesson.id,
                                "video_id": getattr(chunk, "video_id", None),
                                "lesson_title": lesson.title,
                                "module_id": module.id,
                                "module_title": module.title,
                                "course_id": course.id,
                                "course_title": course.title,
                                "content": chunk.content,
                                "start_time_seconds": chunk.start_time_seconds,
                                "end_time_seconds": chunk.end_time_seconds,
                                "start_time_str": seconds_to_time(chunk.start_time_seconds),
                                "end_time_str": seconds_to_time(chunk.end_time_seconds),
                                "similarity": round(float(sim), 4),
                                "is_current_lesson": bool(current_lesson_id and lesson.id == current_lesson_id)
                            }
                except Exception:
                    continue

    scored_chunks = list(best_chunks_by_id.values())
    scored_chunks.sort(key=lambda x: x["similarity"], reverse=True)
    return scored_chunks[:limit]



from app.services.ai_rag_overview_service import (  # noqa: E402, F401
    parse_lesson_duration_seconds,
    get_course_structure_metadata,
    get_knowledge_base_overview,
)
