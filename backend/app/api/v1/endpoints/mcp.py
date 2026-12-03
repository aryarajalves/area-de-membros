"""
Endpoint MCP (Model Context Protocol) — Transporte Streamable HTTP (JSON-RPC 2.0).
Autenticado exclusivamente via API Token (sk_live_...) de Admin/SuperAdmin
com rate limit por token para leitura e escrita.
"""
import hashlib
import json
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Tuple

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from slowapi.util import get_remote_address
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.limiter import limiter
from app.core.logger import logger
from app.models.api_token import ApiToken
from app.models.user import User
from app.services.mcp_rate_limit import (
    MCP_READ_LIMIT,
    MCP_WRITE_MAX_REQUESTS,
    MCP_WRITE_TOOLS,
    MCP_WRITE_WINDOW_SECONDS,
    check_mcp_write_rate_limit,
    get_mcp_rate_limit_key,
)
from app.services.mcp_tier1_service import MCP_TIER1_TOOLS_METADATA, execute_mcp_tool
from app.services.mcp_tier2_service import (
    MCP_TIER2_TOOL_NAMES,
    MCP_TIER2_TOOLS_METADATA,
    execute_mcp_tier2_tool,
)

router = APIRouter(prefix="/mcp", tags=["MCP (Model Context Protocol)"])

MCP_PROTOCOL_VERSION = "2025-03-26"
MCP_SERVER_INFO = {
    "name": "area-de-membros-mcp",
    "version": "1.1.0",
}
ALL_MCP_TOOLS_METADATA = MCP_TIER1_TOOLS_METADATA + MCP_TIER2_TOOLS_METADATA


def require_mcp_api_token(
    authorization: Optional[str] = Header(None),
    x_api_key: Optional[str] = Header(None),
    db: Session = Depends(get_db),
) -> Tuple[ApiToken, User]:
    """
    Valida a chave sk_live_... via X-API-Key ou Authorization: Bearer.
    Exige token ativo, não expirado e pertencente a um usuário admin ou superadmin.
    """
    token_str = None
    if authorization and authorization.lower().startswith("bearer "):
        token_str = authorization[7:].strip()

    raw_api_key = (x_api_key.strip() if x_api_key else None) or (
        token_str if token_str and token_str.startswith("sk_live_") else None
    )

    if not raw_api_key or not raw_api_key.startswith("sk_live_"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Chave de API (sk_live_...) obrigatória para acessar o MCP.",
        )

    key_hash = hashlib.sha256(raw_api_key.encode("utf-8")).hexdigest()
    api_token = (
        db.query(ApiToken)
        .filter(
            or_(ApiToken.token == key_hash, ApiToken.token == raw_api_key),
            ApiToken.is_active == True,
        )
        .first()
    )
    if not api_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Chave de API inválida ou inativa.",
        )

    # Migração transparente de chave legada em texto plano para SHA-256
    if api_token.token == raw_api_key:
        api_token.token = key_hash
        db.commit()

    now = datetime.now(timezone.utc)
    if api_token.expires_at:
        exp = api_token.expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if now > exp:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Chave de API expirada.",
            )

    owner = api_token.user
    if not owner or not owner.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuário associado à chave de API está inativo ou não existe.",
        )

    if owner.role not in ("admin", "superadmin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso ao MCP restrito a tokens de Admin ou SuperAdmin.",
        )

    api_token.last_used_at = now
    db.commit()
    return api_token, owner


def _jsonrpc_result(req_id: Any, result: Dict[str, Any]) -> Dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _jsonrpc_error(req_id: Any, code: int, message: str) -> Dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


@router.get(
    "",
    summary="Descoberta e Metadados do Servidor MCP",
    description="Retorna informações do servidor MCP Tier 1 e Tier 2, versão do protocolo e limites configurados.",
)
@limiter.limit(MCP_READ_LIMIT, key_func=get_mcp_rate_limit_key)
def get_mcp_discovery(
    request: Request,
    auth: Tuple[ApiToken, User] = Depends(require_mcp_api_token),
):
    api_token, _ = auth
    logger.info(f"[MCP] Discovery acessado por token #{api_token.id} ({api_token.masked_token})")
    return {
        "server": MCP_SERVER_INFO,
        "protocolVersion": MCP_PROTOCOL_VERSION,
        "transport": "streamable-http",
        "tier": 2,
        "tools_count": len(ALL_MCP_TOOLS_METADATA),
        "tools": [t["name"] for t in ALL_MCP_TOOLS_METADATA],
        "rate_limits": {
            "read": MCP_READ_LIMIT,
            "write": f"{MCP_WRITE_MAX_REQUESTS}/{MCP_WRITE_WINDOW_SECONDS}s",
        },
    }


@router.delete(
    "",
    summary="Encerrar Sessão MCP",
    description="Endpoint padrão do transporte Streamable HTTP para encerramento de sessão.",
)
@limiter.limit(MCP_READ_LIMIT, key_func=get_mcp_rate_limit_key)
def close_mcp_session(
    request: Request,
    auth: Tuple[ApiToken, User] = Depends(require_mcp_api_token),
):
    api_token, _ = auth
    logger.info(f"[MCP] Sessão encerrada pelo token #{api_token.id} ({api_token.masked_token})")
    return {"status": "closed"}


@router.post(
    "",
    summary="Endpoint JSON-RPC 2.0 do Servidor MCP (Streamable HTTP)",
    description="Recebe requisições JSON-RPC 2.0 do protocolo MCP (initialize, ping, tools/list, tools/call).",
)
@limiter.limit(MCP_READ_LIMIT, key_func=get_mcp_rate_limit_key)
async def handle_mcp_jsonrpc(
    request: Request,
    auth: Tuple[ApiToken, User] = Depends(require_mcp_api_token),
    db: Session = Depends(get_db),
):
    api_token, _ = auth
    try:
        payload = await request.json()
    except Exception:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content=_jsonrpc_error(None, -32700, "JSON inválido na requisição MCP."),
        )

    if not isinstance(payload, dict) or payload.get("jsonrpc") != "2.0" or not payload.get("method"):
        req_id = payload.get("id") if isinstance(payload, dict) else None
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content=_jsonrpc_error(req_id, -32600, "Requisição JSON-RPC 2.0 inválida."),
        )

    req_id = payload.get("id")
    method = str(payload["method"])
    params = payload.get("params") or {}

    if method == "notifications/initialized":
        return Response(status_code=status.HTTP_202_ACCEPTED)

    if method == "initialize":
        return _jsonrpc_result(req_id, {
            "protocolVersion": MCP_PROTOCOL_VERSION,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": MCP_SERVER_INFO,
        })

    if method == "ping":
        return _jsonrpc_result(req_id, {})

    if method == "tools/list":
        return _jsonrpc_result(req_id, {"tools": ALL_MCP_TOOLS_METADATA})

    if method == "tools/call":
        tool_name = params.get("name")
        arguments = params.get("arguments") or {}
        if not tool_name or not isinstance(tool_name, str):
            return _jsonrpc_error(req_id, -32602, "Parâmetro 'name' da ferramenta é obrigatório.")

        if tool_name in MCP_WRITE_TOOLS:
            client_ip = get_remote_address(request) or "unknown"
            allowed, retry_after = check_mcp_write_rate_limit(api_token.id, client_ip)
            if not allowed:
                logger.warning(
                    f"[MCP RateLimit] Limite de escrita excedido para token #{api_token.id} "
                    f"({api_token.masked_token}) na tool '{tool_name}' (IP: {client_ip})"
                )
                return JSONResponse(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    content={
                        "detail": (
                            f"Limite de requisições de escrita no MCP excedido "
                            f"({MCP_WRITE_MAX_REQUESTS} por minuto). Tente novamente em {retry_after}s."
                        )
                    },
                    headers={"Retry-After": str(retry_after)},
                )

        try:
            if tool_name in MCP_TIER2_TOOL_NAMES:
                result_data = await execute_mcp_tier2_tool(tool_name, arguments, db)
            else:
                result_data = execute_mcp_tool(tool_name, arguments, db)
            logger.info(
                f"[MCP] Tool '{tool_name}' executada com sucesso | "
                f"token=#{api_token.id} ({api_token.masked_token})"
            )
            return _jsonrpc_result(req_id, {
                "content": [
                    {
                        "type": "text",
                        "text": json.dumps(
                            result_data,
                            ensure_ascii=False,
                            separators=(",", ":"),
                            default=str,
                        ),
                    }
                ],
                "structuredContent": result_data,
                "isError": False,
            })
        except (ValueError, ValidationError) as val_err:
            logger.warning(
                f"[MCP] Erro de validação na tool '{tool_name}' | "
                f"token=#{api_token.id} ({api_token.masked_token}): {val_err}"
            )
            return _jsonrpc_result(req_id, {
                "content": [{"type": "text", "text": str(val_err)}],
                "isError": True,
            })
        except Exception as exc:
            logger.error(
                f"[MCP] Erro inesperado na tool '{tool_name}' | "
                f"token=#{api_token.id} ({api_token.masked_token}): {exc}"
            )
            return _jsonrpc_error(req_id, -32603, "Erro interno ao executar ferramenta MCP.")

    return _jsonrpc_error(req_id, -32601, f"Método MCP não suportado: '{method}'.")
