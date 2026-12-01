"""
Controle de Rate Limiting específico para o servidor MCP (Model Context Protocol).
Identifica requisições por token de API (hash SHA-256) + IP de origem e aplica
limites separados para leitura (slowapi) e escrita (janela deslizante em memória).
"""
import hashlib
import math
import threading
import time
from collections import defaultdict, deque
from typing import Deque, Dict, Optional, Tuple

from fastapi import Request
from slowapi.util import get_remote_address

MCP_READ_LIMIT = "60/minute"
MCP_WRITE_MAX_REQUESTS = 20
MCP_WRITE_WINDOW_SECONDS = 60

MCP_WRITE_TOOLS = frozenset({
    "create_student",
    "create_invite_link",
    "grant_student_courses",
    "revoke_student_courses",
    "generate_password_reset_link",
    "set_student_ai_tutor",
})

_write_lock = threading.Lock()
_write_buckets: Dict[str, Deque[float]] = defaultdict(deque)


def extract_mcp_api_key(request: Request) -> Optional[str]:
    """Extrai a chave de API sk_live_... dos headers X-API-Key ou Authorization."""
    x_api_key = request.headers.get("x-api-key") or request.headers.get("X-API-Key")
    if x_api_key and x_api_key.strip():
        return x_api_key.strip()

    authorization = request.headers.get("authorization") or request.headers.get("Authorization")
    if authorization and authorization.lower().startswith("bearer "):
        token_str = authorization[7:].strip()
        if token_str.startswith("sk_live_"):
            return token_str
    return None


def get_mcp_rate_limit_key(request: Request) -> str:
    """
    Gera a chave de rate limit por token + IP para evitar que integrações
    na mesma rede/VPS compartilhem o mesmo balde de requisições.
    """
    client_ip = get_remote_address(request) or "unknown"
    raw_key = extract_mcp_api_key(request)
    if raw_key:
        digest = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()[:16]
        return f"mcp_tok:{digest}:{client_ip}"
    return f"mcp_ip:{client_ip}"


def check_mcp_write_rate_limit(
    token_id: int,
    client_ip: str,
    limit: int = MCP_WRITE_MAX_REQUESTS,
    window_seconds: int = MCP_WRITE_WINDOW_SECONDS,
) -> Tuple[bool, int]:
    """
    Verifica e registra uma requisição de escrita no balde de janela deslizante.
    Retorna (allowed, retry_after_seconds).
    """
    now = time.monotonic()
    cutoff = now - window_seconds
    bucket_key = f"{token_id}:{client_ip or 'unknown'}"

    with _write_lock:
        timestamps = _write_buckets[bucket_key]
        while timestamps and timestamps[0] <= cutoff:
            timestamps.popleft()

        if len(timestamps) >= limit:
            oldest = timestamps[0]
            retry_after = max(1, math.ceil(window_seconds - (now - oldest)))
            return False, retry_after

        timestamps.append(now)
        return True, 0


def reset_mcp_rate_limits() -> None:
    """Limpa todos os baldes de rate limit de escrita em memória (uso em testes)."""
    with _write_lock:
        _write_buckets.clear()
