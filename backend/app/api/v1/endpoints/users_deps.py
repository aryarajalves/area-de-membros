from datetime import datetime, timezone
from fastapi import Depends, HTTPException, Header, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import decode_access_token
from app.models.user import User
from app.services.auth_security_service import validate_token_version


def get_current_user(
    authorization: str = Header(None),
    x_api_key: str = Header(None),
    db: Session = Depends(get_db)
) -> User:
    # 1. Suporte a chave de API (ApiToken: sk_live_...)
    token_str = None
    if authorization and authorization.startswith("Bearer "):
        token_str = authorization.split(" ")[1].strip()
    raw_api_key = x_api_key or (token_str if token_str and token_str.startswith("sk_live_") else None)

    if raw_api_key:
        from app.models.api_token import ApiToken
        from sqlalchemy import or_
        import hashlib

        key_hash = hashlib.sha256(raw_api_key.encode("utf-8")).hexdigest()
        api_token = db.query(ApiToken).filter(
            or_(ApiToken.token == key_hash, ApiToken.token == raw_api_key),
            ApiToken.is_active == True
        ).first()
        if not api_token:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Chave de API inválida ou inativa",
            )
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
                    detail="Chave de API expirada",
                )
        api_token.last_used_at = now
        db.commit()
        if not api_token.user or not api_token.user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Usuário associado à chave de API está inativo ou não existe",
            )
        return api_token.user

    # 2. Suporte padrão a JWT Bearer Token
    if not token_str:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token de autenticação não fornecido ou inválido",
        )
    payload = decode_access_token(token_str)
    if not payload or "sub" not in payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido ou expirado",
        )
    user_id = payload.get("sub")
    user = db.query(User).filter(User.id == int(user_id)).first()
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuário inativo ou não encontrado",
        )
    token_ver = payload.get("token_version")
    if not validate_token_version(user, token_ver):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sessão expirada ou invalidada por alteração de credenciais. Faça login novamente.",
        )
    return user


def require_admin_or_superadmin(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role not in ["superadmin", "admin"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso não autorizado para este perfil",
        )
    return current_user


def require_superadmin(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role != "superadmin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Apenas Super Administradores podem acessar este recurso",
        )
    return current_user
