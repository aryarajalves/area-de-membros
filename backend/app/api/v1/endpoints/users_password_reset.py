import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.v1.endpoints.users_deps import require_admin_or_superadmin
from app.core.database import get_db
from app.core.limiter import limiter
from app.core.logger import logger
from app.core.security import get_password_hash
from app.models.user import PasswordResetToken, User
from app.schemas.user import (
    ForgotPasswordRequest,
    PasswordResetConfirm,
    PasswordResetRequestResponse,
    PasswordResetValidateResponse,
)
from app.services.auth_security_service import invalidate_user_sessions

router = APIRouter()


@router.post(
    "/users/{user_id}/reset-password-request",
    response_model=PasswordResetRequestResponse,
    summary="Gerar Link de Redefinição de Senha",
    description="Gera um token seguro e link de recuperação de senha com validade de 24 horas para o usuário especificado. Exige perfil de Superadmin."
)
def request_password_reset(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin)
):
    target_user = db.query(User).filter(User.id == user_id).first()
    if not target_user:
        raise HTTPException(status_code=404, detail="Usuário não encontrado.")

    if target_user.role == "superadmin":
        raise HTTPException(
            status_code=403,
            detail="Não é permitido redefinir a senha do Super Admin."
        )

    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(hours=24)
    token = secrets.token_urlsafe(32)

    reset_token = PasswordResetToken(
        user_id=target_user.id,
        token=token,
        expires_at=expires_at,
        is_used=False
    )
    db.add(reset_token)
    db.commit()

    return PasswordResetRequestResponse(
        reset_url=f"/reset-password?token={token}",
        token=token,
        expires_at=expires_at,
        user_email=target_user.email,
        user_name=target_user.name
    )


@router.post(
    "/forgot-password",
    summary="Solicitar Redefinição de Senha por E-mail",
    description="Envia um link de redefinição de senha (validade de 30 minutos) para o e-mail informado, sem expor se a conta existe."
)
@limiter.limit("5/minute")
async def forgot_password(
    request: Request,
    payload: ForgotPasswordRequest,
    db: Session = Depends(get_db)
):
    from app.core.config import settings
    from app.services.email import send_password_reset_email

    clean_email = payload.email.strip().lower()
    generic_msg = "Se o e-mail estiver cadastrado, enviaremos um link para redefinir sua senha."

    target_user = db.query(User).filter(func.lower(User.email) == clean_email).first()
    if not target_user or not target_user.is_active:
        return {"message": generic_msg}

    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=30)
    token = secrets.token_urlsafe(32)

    reset_token = PasswordResetToken(
        user_id=target_user.id,
        token=token,
        expires_at=expires_at,
        is_used=False
    )
    db.add(reset_token)
    db.commit()

    base_url = (getattr(settings, "FRONTEND_URL", None) or str(request.base_url)).rstrip("/")
    reset_url = f"{base_url}/reset-password?token={token}"

    await send_password_reset_email(
        to_email=target_user.email,
        to_name=target_user.name,
        reset_url=reset_url
    )

    logger.info(f"[AUTH] Solicitação de redefinição de senha processada para o usuário ID {target_user.id}")
    return {"message": generic_msg}


@router.get(
    "/reset-password/validate",
    response_model=PasswordResetValidateResponse,
    summary="Validar Token de Redefinição de Senha",
    description="Valida se o token de recuperação de senha informado existe, se não expirou e se ainda não foi utilizado."
)
def validate_reset_password_token(token: str, db: Session = Depends(get_db)):
    record = db.query(PasswordResetToken).filter(PasswordResetToken.token == token).first()
    if not record:
        return PasswordResetValidateResponse(valid=False, detail="Link de redefinição não encontrado.")

    target_user = db.query(User).filter(User.id == record.user_id).first()
    target_email = target_user.email if target_user else None

    if record.is_used:
        return PasswordResetValidateResponse(
            valid=False,
            email=target_email,
            detail="Este link de redefinição já foi utilizado.",
            already_used=True,
        )

    now = datetime.now(timezone.utc)
    exp = record.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if now > exp:
        return PasswordResetValidateResponse(
            valid=False,
            email=target_email,
            detail="Este link de redefinição expirou.",
            is_expired=True,
        )

    if not target_user:
        return PasswordResetValidateResponse(valid=False, detail="Usuário associado não encontrado.")

    return PasswordResetValidateResponse(
        valid=True,
        email=target_user.email,
        name=target_user.name
    )


@router.post(
    "/reset-password/confirm",
    summary="Confirmar Nova Senha com Token",
    description="Altera a senha do usuário utilizando o token de recuperação validado, aplicando hash criptográfico e invalidando o token."
)
@limiter.limit("5/minute")
def confirm_password_reset(
    request: Request,
    data: PasswordResetConfirm,
    db: Session = Depends(get_db)
):
    record = db.query(PasswordResetToken).filter(PasswordResetToken.token == data.token).first()
    if not record:
        raise HTTPException(status_code=400, detail="Link de redefinição não encontrado.")
    if record.is_used:
        raise HTTPException(status_code=400, detail="Este link de redefinição já foi utilizado.")

    now = datetime.now(timezone.utc)
    exp = record.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if now > exp:
        raise HTTPException(status_code=400, detail="Este link de redefinição expirou.")

    if data.password_confirm is not None and data.password != data.password_confirm:
        raise HTTPException(status_code=400, detail="As senhas digitadas não coincidem.")

    target_user = db.query(User).filter(User.id == record.user_id).first()
    if not target_user:
        raise HTTPException(status_code=404, detail="Usuário não encontrado.")
    if target_user.role == "superadmin":
        raise HTTPException(status_code=403, detail="Não é permitido redefinir senha do Super Admin.")

    target_user.hashed_password = get_password_hash(data.password)
    record.is_used = True
    invalidate_user_sessions(target_user, db)
    db.commit()

    return {"message": "Senha redefinida com sucesso."}
