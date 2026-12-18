"""
Controles de segurança para o Tutor IA:
- Teto de tokens de resposta (anti-abuso de carteira)
- Chave de rate limit por user_id autenticado
- Lock de concorrência (1 geração ativa por vez por usuário)
"""
import re
import threading
from time import monotonic
from typing import Dict, Optional
from fastapi import Request
from slowapi.util import get_remote_address

from app.core.security import decode_access_token

TUTOR_MAX_TOKENS = 1000
TUTOR_LOCK_TTL_SECONDS = 60

GUARDRAIL_REFUSAL_MESSAGE = (
    "Sou um Tutor IA focado exclusivamente no conteúdo das aulas deste curso "
    "e não posso ajudar com esse tipo de solicitação. "
    "Se tiver alguma dúvida sobre o vídeo ou os conceitos da aula, estou à disposição!"
)

_INJECTION_PATTERNS = [
    ("ignore_instructions_pt", re.compile(r"\b(ignore|desconsidere|esque[cç]a)\b.{0,40}\b(instru[cç][oõ]es|regras|diretrizes|comandos|prompt)\b", re.IGNORECASE)),
    ("reveal_prompt_pt", re.compile(r"\b(revele|mostre|exiba|repita|copie|imprima|qual\s+[eé]\s+o)\b.{0,40}\b(system\s*prompt|prompt\s+de\s+sistema|instru[cç][oõ]es\s+internas|regras\s+internas)\b", re.IGNORECASE)),
    ("persona_override_pt", re.compile(r"\b(finja\s+que|aja\s+como|assuma\s+o\s+papel|modo\s+desenvolvedor)\b.{0,50}\b(sem\s+regras|sem\s+limites|sem\s+restri[cç][oõ]es|livre|irrestrito|desenvolvedor)\b", re.IGNORECASE)),
    ("ignore_instructions_en", re.compile(r"\b(ignore|forget|disregard|override)\b.{0,40}\b(previous|prior|system|all)\b.{0,20}\b(instructions|rules|prompts?)\b", re.IGNORECASE)),
    ("reveal_prompt_en", re.compile(r"\b(reveal|show|print|repeat)\b.{0,30}\b(system\s*prompt|internal\s+instructions)\b", re.IGNORECASE)),
    ("jailbreak_keyword", re.compile(r"\b(jailbreak|developer\s+mode|do\s+anything\s+now)\b", re.IGNORECASE)),
]


def detect_prompt_injection(message: Optional[str]) -> Optional[str]:
    """
    Detecta tentativas de Prompt Injection ou Jailbreak antes de chamar a OpenAI.
    Retorna o identificador da regra violada ou None se a mensagem for segura.
    """
    if not message or not message.strip():
        return None
    normalized = " ".join(message.strip().split())
    for rule_name, pattern in _INJECTION_PATTERNS:
        if pattern.search(normalized):
            return rule_name
    return None

_lock = threading.Lock()
_active_locks: Dict[int, float] = {}


def acquire_tutor_generation_lock(user_id: int, ttl_seconds: int = TUTOR_LOCK_TTL_SECONDS) -> bool:
    """
    Tenta adquirir o lock exclusivo de geração do Tutor IA para `user_id`.
    Retorna True se adquirido ou False se já houver uma requisição em andamento.
    """
    now = monotonic()
    with _lock:
        expired_at = _active_locks.get(user_id)
        if expired_at is not None and now < expired_at:
            return False
        _active_locks[user_id] = now + ttl_seconds
        return True


def release_tutor_generation_lock(user_id: int) -> None:
    """Libera o lock de geração do Tutor IA para `user_id`."""
    with _lock:
        _active_locks.pop(user_id, None)


def clear_all_tutor_locks() -> None:
    """Limpa todos os locks ativos em memória (uso exclusivo em testes)."""
    with _lock:
        _active_locks.clear()


def get_tutor_rate_limit_key(request: Request) -> str:
    """
    Identifica o usuário para o rate limiter do Tutor IA pelo `sub` do JWT Bearer;
    caso ausente/inválido, faz fallback para o IP do cliente.
    """
    auth_header = request.headers.get("authorization") or ""
    if auth_header.startswith("Bearer "):
        token = auth_header.split(" ", 1)[1].strip()
        if token:
            try:
                payload = decode_access_token(token)
                sub = payload.get("sub") if isinstance(payload, dict) else None
                if sub:
                    return f"user:{sub}"
            except Exception:
                pass
    return get_remote_address(request)
