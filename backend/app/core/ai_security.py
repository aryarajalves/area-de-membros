"""
Controles de segurança para o Tutor IA:
- Teto de tokens de resposta (anti-abuso de carteira)
- Chave de rate limit por user_id autenticado
- Lock de concorrência (1 geração ativa por vez por usuário)
"""
import threading
from time import monotonic
from typing import Dict
from fastapi import Request
from slowapi.util import get_remote_address

from app.core.security import decode_access_token

TUTOR_MAX_TOKENS = 1000
TUTOR_LOCK_TTL_SECONDS = 60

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
