import hashlib
import json
import re
import unicodedata
from typing import Any, Dict, Optional

from app.core.config import settings
from app.core.logger import logger

_sync_redis_client: Optional[Any] = None


def get_redis_client() -> Optional[Any]:
    """Retorna cliente Redis síncrono com timeout curto e fallback silencioso."""
    global _sync_redis_client
    if not settings.REDIS_URL or not settings.REDIS_URL.strip():
        return None
    if _sync_redis_client is not None:
        return _sync_redis_client
    try:
        import redis
        _sync_redis_client = redis.Redis.from_url(
            settings.REDIS_URL,
            decode_responses=True,
            socket_timeout=1.0,
            socket_connect_timeout=1.0,
        )
        return _sync_redis_client
    except Exception:
        return None

TUTOR_ANSWER_CACHE_TTL_SECONDS = 3600  # 1 hora
TUTOR_META_CACHE_TTL_SECONDS = 300    # 5 minutos
_VERSION_KEY = "tutor_ia:cache_version"


def normalize_tutor_question(text: Optional[str]) -> str:
    """
    Normaliza pergunta removendo acentos, pontuação e espaços extras para
    identificar perguntas idênticas (ex.: cliques em Dúvidas Frequentes).
    """
    if not text:
        return ""
    nfkd = unicodedata.normalize("NFKD", text.strip().lower())
    without_accents = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    alnum_only = re.sub(r"[^a-z0-9\s]", " ", without_accents)
    return " ".join(alnum_only.split())


def _get_cache_version(redis_client: Any) -> str:
    try:
        ver = redis_client.get(_VERSION_KEY)
        if ver:
            return str(ver)
    except Exception:
        pass
    return "0"


def invalidate_tutor_cache() -> None:
    """Incrementa a versão global de cache do Tutor IA (ex.: ao alterar prompt/settings)."""
    client = get_redis_client()
    if not client:
        return
    try:
        client.incr(_VERSION_KEY)
        logger.info("[TUTOR CACHE] Versão de cache incrementada (invalidação global).")
    except Exception as exc:
        logger.warning(f"[TUTOR CACHE] Falha ao invalidar cache: {exc}")


def _build_answer_cache_key(
    version: str,
    course_id: int,
    lesson_id: Optional[int],
    normalized_question: str,
) -> str:
    q_hash = hashlib.sha256(normalized_question.encode("utf-8")).hexdigest()[:24]
    lesson_part = str(lesson_id) if lesson_id is not None else "course"
    return f"tutor_ia:ans:v{version}:{course_id}:{lesson_part}:{q_hash}"


def get_cached_tutor_answer(
    course_id: int,
    lesson_id: Optional[int],
    user_message: str,
) -> Optional[Dict[str, Any]]:
    """Retorna resposta cacheada no Redis para pergunta idêntica, ou None."""
    norm = normalize_tutor_question(user_message)
    if len(norm) < 6:
        return None
    client = get_redis_client()
    if not client:
        return None
    try:
        ver = _get_cache_version(client)
        key = _build_answer_cache_key(ver, course_id, lesson_id, norm)
        raw = client.get(key)
        if not raw:
            return None
        parsed = json.loads(raw)
        if isinstance(parsed, dict) and parsed.get("reply"):
            return parsed
    except Exception as exc:
        logger.warning(f"[TUTOR CACHE] Erro ao ler cache de resposta: {exc}")
    return None


def set_cached_tutor_answer(
    course_id: int,
    lesson_id: Optional[int],
    user_message: str,
    reply: str,
    related_lessons: list,
    ttl_seconds: int = TUTOR_ANSWER_CACHE_TTL_SECONDS,
) -> None:
    """Salva resposta do Tutor IA no Redis para perguntas idênticas subsequentes."""
    norm = normalize_tutor_question(user_message)
    if len(norm) < 6 or not reply:
        return
    client = get_redis_client()
    if not client:
        return
    try:
        ver = _get_cache_version(client)
        key = _build_answer_cache_key(ver, course_id, lesson_id, norm)
        payload = json.dumps(
            {"reply": reply, "related_lessons": related_lessons or []},
            ensure_ascii=False,
        )
        client.set(key, payload, ex=ttl_seconds)
    except Exception as exc:
        logger.warning(f"[TUTOR CACHE] Erro ao gravar cache de resposta: {exc}")


def get_cached_course_structure(course_id: int, enrolled_hash: str) -> Optional[str]:
    """Lê metadados estruturais do curso cacheados no Redis (TTL curto)."""
    client = get_redis_client()
    if not client:
        return None
    try:
        ver = _get_cache_version(client)
        key = f"tutor_ia:struct:v{ver}:{course_id}:{enrolled_hash}"
        val = client.get(key)
        return str(val) if val else None
    except Exception:
        return None


def set_cached_course_structure(
    course_id: int,
    enrolled_hash: str,
    structure_text: str,
    ttl_seconds: int = TUTOR_META_CACHE_TTL_SECONDS,
) -> None:
    """Armazena metadados estruturais do curso no Redis para evitar queries repetidas."""
    if not structure_text:
        return
    client = get_redis_client()
    if not client:
        return
    try:
        ver = _get_cache_version(client)
        key = f"tutor_ia:struct:v{ver}:{course_id}:{enrolled_hash}"
        client.set(key, structure_text, ex=ttl_seconds)
    except Exception:
        pass
