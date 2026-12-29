"""
Utilitário de Fatiamento (Chunking) de Áudio para Transcrição com OpenAI Whisper.
Permite transcrever vídeos e áudios longos (1h, 2h, 4h+) dividindo-os em pedaços cronológicos menores
para evitar timeouts de rede e ultrapassar o limite rígido de 25 MB do Whisper.
"""
import json
import os
import subprocess
from typing import List, Dict, Any, Optional

from app.core.config import settings
from app.core.logger import logger


def get_audio_duration_seconds(audio_path: str) -> float:
    """Extrai a duração exata do áudio em segundos via ffprobe com tratamento seguro."""
    if not audio_path or not os.path.exists(audio_path):
        return 0.0
    try:
        cmd = [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            audio_path
        ]
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if res.returncode == 0 and res.stdout.strip():
            return float(res.stdout.strip())
    except Exception as e:
        logger.warning(f"[AudioChunker] Falha ao ler duração com ffprobe: {e}")
    return 0.0


def split_audio_into_chunks(
    audio_path: str,
    chunk_duration_sec: int = 1200,
    output_dir: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    Divide um áudio em partes (chunks) menores usando FFmpeg rápido sem perda de fidelidade.
    
    Args:
        audio_path: Caminho do arquivo de áudio mono original (MP3).
        chunk_duration_sec: Tamanho de cada fatia em segundos (padrão 1200s = 20 minutos).
        output_dir: Diretório onde salvar os chunks (padrão mesmo diretório do arquivo).
        
    Returns:
        Lista de dicionários contendo os metadados e caminhos de cada chunk:
        [
            {"chunk_index": 0, "path": ".../chunk_0.mp3", "offset_sec": 0.0, "duration_sec": 1200.0},
            ...
        ]
    """
    if not os.path.exists(audio_path):
        raise FileNotFoundError(f"Arquivo de áudio não encontrado: {audio_path}")

    duration = get_audio_duration_seconds(audio_path)
    file_size_mb = os.path.getsize(audio_path) / (1024 * 1024)

    # Se o áudio tiver 25 minutos ou menos E menos de 24 MB, não precisa de chunking
    if duration <= (chunk_duration_sec + 300) and file_size_mb <= 24.0:
        return [{
            "chunk_index": 0,
            "path": audio_path,
            "offset_sec": 0.0,
            "duration_sec": duration,
            "is_single": True
        }]

    target_dir = output_dir or os.path.dirname(audio_path)
    os.makedirs(target_dir, exist_ok=True)

    chunks = []
    chunk_index = 0
    current_start = 0.0
    min_trailing_sec = 15.0
    min_valid_chunk_sec = 0.5

    logger.info(
        f"[AudioChunker] Áudio longo detectado ({duration:.1f}s / {file_size_mb:.2f} MB). "
        f"Iniciando fatiamento em chunks de {chunk_duration_sec}s..."
    )

    while current_start < duration:
        remaining = duration - current_start
        if chunks and remaining < min_valid_chunk_sec:
            logger.info(
                f"[AudioChunker] Ignorando sobra final minúscula ({remaining:.2f}s) "
                f"no offset {current_start:.1f}s para evitar erro audio_too_short no Whisper."
            )
            break

        # Se a sobra após este bloco for pequena (< 15s), absorve no bloco atual
        if remaining <= float(chunk_duration_sec) + min_trailing_sec:
            current_dur = remaining
        else:
            current_dur = float(chunk_duration_sec)

        chunk_filename = f"chunk_{chunk_index:03d}.mp3"
        chunk_path = os.path.join(target_dir, chunk_filename)

        # Extração de fatia rápida usando FFmpeg
        cmd = [
            "ffmpeg", "-y",
            "-ss", str(current_start),
            "-t", str(current_dur),
            "-i", audio_path,
            "-acodec", "copy",
            chunk_path
        ]
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

        # Fallback de re-encode caso o codec copy encontre incompatibilidade de headers
        if res.returncode != 0 or not os.path.exists(chunk_path) or os.path.getsize(chunk_path) == 0:
            logger.warning(f"[AudioChunker] Codec copy falhou no chunk {chunk_index}, usando re-encode...")
            fallback_cmd = [
                "ffmpeg", "-y",
                "-ss", str(current_start),
                "-t", str(current_dur),
                "-i", audio_path,
                "-vn", "-ar", "16000", "-ac", "1", "-b:a", "32k",
                chunk_path
            ]
            subprocess.run(fallback_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

        if not os.path.exists(chunk_path) or os.path.getsize(chunk_path) == 0:
            logger.warning(
                f"[AudioChunker] Chunk {chunk_index} (offset {current_start:.1f}s, duração {current_dur:.2f}s) "
                f"ficou vazio (0 bytes) e será ignorado."
            )
            current_start += current_dur
            continue

        chunks.append({
            "chunk_index": chunk_index,
            "path": chunk_path,
            "offset_sec": current_start,
            "duration_sec": current_dur,
            "is_single": False
        })

        chunk_index += 1
        current_start += current_dur

    logger.info(f"[AudioChunker] Fatiamento concluído com sucesso: {len(chunks)} chunks gerados.")
    return chunks


def merge_transcription_chunks(chunks_results: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Combina os resultados de transcrição de múltiplos chunks em uma estrutura unificada,
    recalculando e ajustando com precisão os timestamps (start e end) de cada segmento.
    """
    if not chunks_results:
        return {
            "text": "",
            "full_transcript": "",
            "segments": []
        }

    combined_texts = []
    combined_segments = []

    for item in sorted(chunks_results, key=lambda x: x.get("chunk_index", 0)):
        offset_sec = float(item.get("offset_sec", 0.0))
        chunk_data = item.get("result", {})

        chunk_text = (chunk_data.get("text") or chunk_data.get("full_transcript") or "").strip()
        if chunk_text:
            combined_texts.append(chunk_text)

        raw_segments = chunk_data.get("segments") or []
        for seg in raw_segments:
            seg_copy = dict(seg)
            if "start" in seg_copy and isinstance(seg_copy["start"], (int, float)):
                seg_copy["start"] = round(float(seg_copy["start"]) + offset_sec, 2)
            if "end" in seg_copy and isinstance(seg_copy["end"], (int, float)):
                seg_copy["end"] = round(float(seg_copy["end"]) + offset_sec, 2)
            combined_segments.append(seg_copy)

    full_transcript = " ".join(combined_texts).strip()

    return {
        "text": full_transcript,
        "full_transcript": full_transcript,
        "segments": combined_segments
    }


# Registro em memória (fallback local) + sincronia distribuída via Redis para multi-worker
_TRANSCRIPTION_PROGRESS: Dict[int, Dict[str, Any]] = {}
_REDIS_PROGRESS_PREFIX = "area_membros:transcription_progress:"
_REDIS_PROGRESS_TTL_SEC = 7200
_sync_redis_client: Optional[Any] = None
_sync_redis_checked: bool = False


def _get_sync_redis() -> Optional[Any]:
    """Retorna cliente Redis síncrono reutilizável para compartilhar progresso entre workers."""
    global _sync_redis_client, _sync_redis_checked
    if _sync_redis_checked:
        return _sync_redis_client
    _sync_redis_checked = True
    redis_url = (getattr(settings, "REDIS_URL", None) or "").strip()
    if not redis_url:
        return None
    try:
        import redis
        client = redis.Redis.from_url(
            redis_url,
            decode_responses=True,
            socket_timeout=1.5,
            socket_connect_timeout=1.5,
        )
        client.ping()
        _sync_redis_client = client
    except Exception as exc:
        logger.warning(f"[AudioChunker] Redis indisponível para progresso de transcrição ({exc}). Usando memória local.")
        _sync_redis_client = None
    return _sync_redis_client


def set_transcription_progress(
    lesson_id: int,
    percent: int,
    step_text: str,
    estimated_remaining_seconds: Optional[int] = None,
    audio_duration_seconds: Optional[float] = None
) -> None:
    """Atualiza o progresso real em tempo real de uma aula em processamento (monotônico + Redis)."""
    if not lesson_id:
        return
    prev = get_transcription_progress(lesson_id)
    prev_pct = int(prev.get("progress_percent") or 0)
    clamped_pct = max(1, min(99, int(percent)))
    # Garante progresso monotônico (nunca regride entre partes ou blocos da mesma execução)
    effective_pct = max(prev_pct, clamped_pct)
    payload = {
        "progress_percent": effective_pct,
        "progress_step": step_text,
        "estimated_remaining_seconds": estimated_remaining_seconds if estimated_remaining_seconds is not None else prev.get("estimated_remaining_seconds"),
        "audio_duration_seconds": audio_duration_seconds if audio_duration_seconds is not None else prev.get("audio_duration_seconds")
    }
    _TRANSCRIPTION_PROGRESS[lesson_id] = payload
    client = _get_sync_redis()
    if client is not None:
        try:
            client.set(f"{_REDIS_PROGRESS_PREFIX}{lesson_id}", json.dumps(payload), ex=_REDIS_PROGRESS_TTL_SEC)
        except Exception as exc:
            logger.warning(f"[AudioChunker] Falha ao gravar progresso da aula {lesson_id} no Redis: {exc}")


def get_transcription_progress(lesson_id: int) -> Dict[str, Any]:
    """Recupera o estado de progresso atual de uma aula em processamento (Redis com fallback local)."""
    if not lesson_id:
        return {}
    client = _get_sync_redis()
    if client is not None:
        try:
            raw = client.get(f"{_REDIS_PROGRESS_PREFIX}{lesson_id}")
            if raw:
                data = json.loads(raw)
                if isinstance(data, dict):
                    _TRANSCRIPTION_PROGRESS[lesson_id] = data
                    return data
        except Exception as exc:
            logger.warning(f"[AudioChunker] Falha ao ler progresso da aula {lesson_id} no Redis: {exc}")
    return _TRANSCRIPTION_PROGRESS.get(lesson_id, {})


def clear_transcription_progress(lesson_id: int) -> None:
    """Remove o estado temporário de progresso após conclusão ou falha."""
    if lesson_id in _TRANSCRIPTION_PROGRESS:
        _TRANSCRIPTION_PROGRESS.pop(lesson_id, None)
    client = _get_sync_redis()
    if client is not None:
        try:
            client.delete(f"{_REDIS_PROGRESS_PREFIX}{lesson_id}")
        except Exception as exc:
            logger.warning(f"[AudioChunker] Falha ao limpar progresso da aula {lesson_id} no Redis: {exc}")

