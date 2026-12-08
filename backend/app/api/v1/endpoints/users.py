import os
import uuid
import secrets
import json
from datetime import datetime, timedelta, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status, Header, UploadFile, File, Request
from app.core.limiter import limiter
from fastapi.responses import FileResponse
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.config import settings
from app.core.logger import logger
from app.core.security import (
    verify_password, get_password_hash, create_access_token, decode_access_token
)
from app.models.user import User, Invite, PasswordResetToken, RegistrationVerification
from app.models.course import UserCourse
from app.services.course_bundle_service import grant_bundle_access_for_user
from app.services.course_access import notify_user_course_access_updated
from app.services.email import send_verification_email
from app.schemas.user import (
    UserLogin, Token, CourseAccessItem, UserResponse, UserUpdate, UserManualCreate,
    UserProfileUpdate, BulkDeleteRequest, InviteCreate, InviteResponse,
    PaginatedUsersResponse, PaginatedInvitesResponse,
    InviteValidateResponse, RegisterWithInvite, RegisterInitiateResponse,
    VerifyCodeRequest, ResendCodeRequest, PasswordResetRequestResponse,
    PasswordResetConfirm, PasswordResetValidateResponse, validate_password_strength_func,
    ForgotPasswordRequest
)

router = APIRouter(prefix="/auth", tags=["Autenticação e Usuários"])

from app.services.course_access_utils import (
    ACCESS_DURATION_DAYS, calculate_course_expiration, _parse_invite_courses
)
from app.services.auth_security_service import (
    check_account_lockout, record_failed_login, reset_failed_login,
    invalidate_user_sessions, enforce_single_session_on_login,
    validate_token_version, track_user_login_and_dispatch, maybe_rehash_user_password, MAX_FAILED_ATTEMPTS
)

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

@router.post(
    "/login",
    response_model=Token,
    summary="Realizar Login de Usuário",
    description="Autentica aluno ou administrador com e-mail e senha (Argon2id + Pepper) e retorna o Token de Acesso JWT."
)
@limiter.limit("5/minute")
def login(request: Request, login_data: UserLogin, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == login_data.email).first()
    if user:
        lock_minutes = check_account_lockout(user, db)
        if lock_minutes is not None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Conta temporariamente bloqueada por excesso de tentativas incorretas. Tente novamente em {lock_minutes} minuto(s).",
            )
    if not user or not verify_password(login_data.password, user.hashed_password):
        if user:
            fail_info = record_failed_login(user, db)
            if fail_info["locked"]:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Conta temporariamente bloqueada por {fail_info['lockout_minutes']} minutos após tentativas incorretas consecutivas.",
                )
            remaining = fail_info["remaining_attempts"]
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"Email ou senha incorretos. Tentativas restantes: {remaining}.",
            )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email ou senha incorretos",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Usuário inativo",
        )
    reset_failed_login(user, db)
    maybe_rehash_user_password(user, login_data.password, db)
    current_token_version = enforce_single_session_on_login(user, db)
    track_user_login_and_dispatch(user, db)

    access_token = create_access_token(data={
        "sub": str(user.id),
        "role": user.role,
        "token_version": current_token_version
    })
    return Token(
        access_token=access_token,
        token_type="bearer",
        user=user
    )

@router.post(
    "/refresh",
    response_model=Token,
    summary="Renovar Token de Acesso (Sliding Session)",
    description="Emite um novo token JWT com validade renovada (7 dias) para o usuário autenticado ativo."
)
def refresh_access_token(
    current_user: User = Depends(get_current_user),
):
    new_token = create_access_token(data={
        "sub": str(current_user.id),
        "role": current_user.role,
        "token_version": current_user.token_version or 1,
    })
    return Token(
        access_token=new_token,
        token_type="bearer",
        user=current_user,
    )

@router.post(
    "/logout",
    summary="Encerrar Sessão",
    description="Invalida os tokens de acesso atuais do usuário autenticado."
)
def logout(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    invalidate_user_sessions(current_user, db)
    return {"message": "Sessão encerrada com sucesso."}

@router.get(
    "/me",
    response_model=UserResponse,
    summary="Obter Perfil do Usuário Logado",
    description="Retorna os dados do usuário atualmente autenticado a partir do token JWT."
)
def get_me(current_user: User = Depends(get_current_user)):
    return current_user

@router.get(
    "/users",
    response_model=PaginatedUsersResponse,
    summary="Listar Todos os Usuários",
    description="Retorna usuários paginados (máx 100) com filtros no banco e cursos vinculados (Apenas Admin/SuperAdmin)."
)
def list_users(
    page: int = Query(1, ge=1, description="Página atual"),
    limit: int = Query(20, ge=1, le=100, description="Itens por página (máx 100)"),
    search: Optional[str] = Query(None, description="Busca por nome, e-mail ou telefone"),
    role: Optional[str] = Query(None, description="Filtro de perfil"),
    ddi: Optional[str] = Query(None, description="Filtro de DDI"),
    ddd: Optional[str] = Query(None, description="Filtro de DDD"),
    month: Optional[str] = Query(None, description="Filtro por mês de cadastro"),
    date: Optional[str] = Query(None, description="Filtro por data específica YYYY-MM-DD"),
    sort: str = Query("newest", description="'newest' ou 'oldest'"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin)
):
    from app.services.user_listing_service import list_users_paginated
    return list_users_paginated(
        db=db,
        page=page,
        limit=limit,
        search=search,
        role=role,
        ddi=ddi,
        ddd=ddd,
        month=month,
        date_str=date,
        sort=sort,
    )

@router.post(
    "/users",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Criar Usuário Manualmente",
    description="Cadastra um novo usuário diretamente com senha definida e cursos liberados, sem necessidade de confirmação por e-mail. Exige perfil de Superadmin."
)
def create_user_manual(
    user_in: UserManualCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin)
):
    # 1. Verifica se já existe usuário com este e-mail
    existing = db.query(User).filter(User.email == user_in.email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Este e-mail já está cadastrado no sistema."
        )

    # 2. Valida e normaliza tipo de usuário (inclui 'aluno_interno' -> role='aluno' + is_internal_student=True)
    if user_in.role not in ["admin", "aluno", "aluno_interno"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Perfil inválido. Permitido apenas 'aluno', 'aluno_interno' ou 'admin'."
        )
    normalized_role = "aluno" if user_in.role == "aluno_interno" else user_in.role
    is_internal = True if user_in.role == "aluno_interno" else bool(user_in.is_internal_student)
    if normalized_role != "aluno":
        is_internal = False

    # 3. Valida requisitos da senha (mínimo 12 caracteres, maiúscula, minúscula, número e símbolo especial)
    try:
        validate_password_strength_func(user_in.password.strip() if user_in.password else "")
    except ValueError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(err)
        )

    # 4. Hash da senha com Argon2id + Pepper
    hashed_pwd = get_password_hash(user_in.password.strip())

    # 5. Criação do usuário
    new_user = User(
        email=user_in.email.strip().lower(),
        name=user_in.name.strip(),
        phone=user_in.phone.strip() if user_in.phone else None,
        birth_date=user_in.birth_date,
        hashed_password=hashed_pwd,
        role=normalized_role,
        is_internal_student=is_internal,
        is_active=True
    )
    db.add(new_user)
    db.flush()

    now = datetime.now(timezone.utc)
    # 6. Se for aluno e tiver cursos selecionados, vincula
    if normalized_role == "aluno":
        access_items = []
        if user_in.course_access is not None:
            access_items = user_in.course_access
        elif user_in.course_ids is not None:
            access_items = [
                CourseAccessItem(course_id=cid, access_duration="lifetime")
                for cid in user_in.course_ids
            ]

        seen_cids = set()
        for item in access_items:
            if item.course_id in seen_cids:
                continue
            seen_cids.add(item.course_id)
            dur = item.access_duration or "lifetime"
            exp = calculate_course_expiration(dur, now)
            db.add(UserCourse(
                user_id=new_user.id,
                course_id=item.course_id,
                access_duration=dur,
                expires_at=exp
            ))
        grant_bundle_access_for_user(db, new_user.id, list(seen_cids))

    db.commit()
    db.refresh(new_user)

    if new_user.role == "aluno":
        try:
            from app.services.funnel_service import dispatch_student_created_funnels
            dispatch_student_created_funnels(db, new_user.id)
        except Exception as fn_err:
            logger.error(f"[UserCreateManual] Falha ao acionar funis para aluno #{new_user.id}: {fn_err}")

    assigned_ucs = db.query(UserCourse).filter(UserCourse.user_id == new_user.id).all()
    res = UserResponse.model_validate(new_user)
    res.course_ids = [uc.course_id for uc in assigned_ucs]
    res.course_access = [
        CourseAccessItem(
            course_id=uc.course_id,
            access_duration=uc.access_duration or "lifetime",
            expires_at=uc.expires_at
        )
        for uc in assigned_ucs
    ]
    return res

@router.patch(
    "/users/{user_id}",
    response_model=UserResponse,
    summary="Atualizar Usuário",
    description="Atualiza nome, perfil de permissão (admin/user/aluno), status ativo e cursos liberados com seus respectivos prazos de acesso. Exige perfil de Superadmin."
)
def update_user(
    user_id: int,
    user_update: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin)
):
    target_user = db.query(User).filter(User.id == user_id).first()
    if not target_user:
        raise HTTPException(status_code=404, detail="Usuário não encontrado.")

    # Regra: Não pode editar o superadmin
    if target_user.role == "superadmin":
        raise HTTPException(
            status_code=403,
            detail="Não é permitido editar as informações do Super Admin."
        )

    # Apenas admin, user, aluno ou aluno_interno podem ser atribuídos
    if user_update.role not in ["admin", "user", "aluno", "aluno_interno"]:
        raise HTTPException(status_code=400, detail="Perfil inválido.")

    normalized_role = "aluno" if user_update.role == "aluno_interno" else user_update.role
    is_internal = True if user_update.role == "aluno_interno" else (
        bool(user_update.is_internal_student) if user_update.is_internal_student is not None else False
    )
    if normalized_role != "aluno":
        is_internal = False

    target_user.role = normalized_role
    target_user.is_internal_student = is_internal
    if user_update.name is not None:
        target_user.name = user_update.name
    if user_update.phone is not None:
        target_user.phone = user_update.phone.strip() if user_update.phone else None
    if "birth_date" in user_update.model_fields_set:
        target_user.birth_date = user_update.birth_date

    # Atualiza cursos liberados e tempos de acesso se informado
    if user_update.course_access is not None or user_update.course_ids is not None:
        existing_ucs = db.query(UserCourse).filter(UserCourse.user_id == user_id).all()
        existing_map = {uc.course_id: uc for uc in existing_ucs}
        db.query(UserCourse).filter(UserCourse.user_id == user_id).delete()

        if normalized_role == "aluno":
            now = datetime.now(timezone.utc)
            items_to_save = []
            if user_update.course_access is not None:
                for item in user_update.course_access:
                    items_to_save.append((item.course_id, item.access_duration or "lifetime"))
            elif user_update.course_ids is not None:
                for cid in user_update.course_ids:
                    prev_dur = existing_map[cid].access_duration if cid in existing_map else "lifetime"
                    items_to_save.append((cid, prev_dur or "lifetime"))

            seen_cids = set()
            for cid, dur in items_to_save:
                if cid in seen_cids:
                    continue
                seen_cids.add(cid)
                if cid in existing_map and (existing_map[cid].access_duration or "lifetime") == dur:
                    exp = None if dur == "lifetime" else (existing_map[cid].expires_at or calculate_course_expiration(dur, now))
                else:
                    exp = calculate_course_expiration(dur, now)
                db.add(UserCourse(
                    user_id=user_id,
                    course_id=cid,
                    access_duration=dur,
                    expires_at=exp
                ))
            grant_bundle_access_for_user(db, user_id, list(seen_cids))

    db.commit()
    db.refresh(target_user)

    updated_ucs = db.query(UserCourse).filter(UserCourse.user_id == user_id).all()
    if user_update.course_access is not None or user_update.course_ids is not None:
        notify_user_course_access_updated(user_id, [uc.course_id for uc in updated_ucs])
    res = UserResponse.model_validate(target_user)
    res.course_ids = [uc.course_id for uc in updated_ucs]
    res.course_access = [
        CourseAccessItem(
            course_id=uc.course_id,
            access_duration=uc.access_duration or "lifetime",
            expires_at=uc.expires_at
        )
        for uc in updated_ucs
    ]
    return res

@router.delete(
    "/users/{user_id}",
    summary="Excluir Usuário",
    description="Exclui definitivamente um usuário da plataforma. Não permite excluir Superadmin ou o próprio usuário logado. Exige perfil de Superadmin."
)
def delete_user(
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
            detail="Não é permitido excluir o Super Admin."
        )

    if target_user.id == current_user.id:
        raise HTTPException(
            status_code=400,
            detail="Não é permitido excluir seu próprio usuário atual."
        )

    db.delete(target_user)
    db.commit()
    return {"message": "Usuário excluído com sucesso."}

@router.post(
    "/users/bulk-delete",
    summary="Excluir Usuários em Lote",
    description="Remove múltiplos usuários selecionados de uma só vez, preservando automaticamente contas Superadmin e o usuário logado. Exige perfil de Superadmin."
)
def bulk_delete_users(
    data: BulkDeleteRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin)
):
    if not data.ids:
        raise HTTPException(status_code=400, detail="Nenhum usuário selecionado.")

    users_to_delete = db.query(User).filter(User.id.in_(data.ids)).all()
    deleted_count = 0
    for u in users_to_delete:
        if u.role == "superadmin":
            continue # Ignora superadmin por segurança
        if u.id == current_user.id:
            continue # Ignora o próprio usuário logado
        db.delete(u)
        deleted_count += 1

    db.commit()
    return {"message": f"{deleted_count} usuário(s) excluído(s) com sucesso.", "deleted_count": deleted_count}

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

    # Regra: Não pode redefinir senha do Super Admin por esse fluxo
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
    from app.services.email import send_password_reset_email
    from app.core.config import settings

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

@router.post(
    "/invites",
    response_model=InviteResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Criar Convite de Acesso",
    description="Gera um link de convite exclusivo com validade configurável em horas e cursos pré-vinculados (vitalício, 1 ano, etc). Exige perfil de Superadmin."
)
def create_invite(
    invite_in: InviteCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin)
):
    if invite_in.role not in ["admin", "user", "aluno"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Tipo de usuário inválido para convite. Apenas 'admin', 'user' ou 'aluno' são permitidos.",
        )

    duration = invite_in.duration_hours
    expires_at = None
    time_rem_str = "Indefinido"
    if duration and duration > 0:
        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(hours=duration)
        time_rem_str = f"{duration}h"

    token = secrets.token_urlsafe(32)

    allowed_courses_json = None
    access_items = []
    if invite_in.course_access is not None:
        access_items = [
            {"course_id": item.course_id, "access_duration": item.access_duration or "lifetime"}
            for item in invite_in.course_access
        ]
        allowed_courses_json = json.dumps(access_items)
    elif invite_in.course_ids is not None:
        access_items = [
            {"course_id": cid, "access_duration": "lifetime"}
            for cid in invite_in.course_ids
        ]
        allowed_courses_json = json.dumps(access_items)

    invite = Invite(
        token=token,
        role=invite_in.role,
        expires_at=expires_at,
        is_used=False,
        allowed_course_ids=allowed_courses_json
    )
    db.add(invite)
    db.commit()
    db.refresh(invite)

    c_ids, c_access = _parse_invite_courses(invite.allowed_course_ids)
    invite_res = InviteResponse.model_validate(invite)
    invite_res.invite_url = f"/register?token={token}"
    invite_res.is_expired = False
    invite_res.time_remaining = time_rem_str
    invite_res.allowed_course_ids = c_ids
    invite_res.course_access = c_access
    return invite_res

def format_time_remaining(expires_at: Optional[datetime]) -> str:
    if expires_at is None:
        return "Indefinido"
    now = datetime.now(timezone.utc)
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    diff = expires_at - now
    if diff.total_seconds() <= 0:
        return "Expirado"
    days = diff.days
    hours = diff.seconds // 3600
    minutes = (diff.seconds % 3600) // 60
    if days > 0:
        return f"{days}d {hours}h restantes"
    if hours > 0:
        return f"{hours}h {minutes}m restantes"
    return f"{minutes}m restantes"

@router.get(
    "/invites",
    response_model=PaginatedInvitesResponse,
    summary="Listar Convites de Acesso",
    description="Retorna os convites gerados paginados no banco com filtro de status (máx 100 por página). Exige Admin/Superadmin."
)
def list_invites(
    page: int = Query(1, ge=1, description="Página atual"),
    limit: int = Query(20, ge=1, le=100, description="Itens por página (máx 100)"),
    status_filter: Optional[str] = Query(None, alias="status", description="'all', 'used', 'expired', 'pending'"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin)
):
    from app.services.user_listing_service import list_invites_paginated
    return list_invites_paginated(
        db=db,
        page=page,
        limit=limit,
        status_filter=status_filter,
        parse_invite_courses_fn=_parse_invite_courses,
        format_time_remaining_fn=format_time_remaining,
    )

@router.delete(
    "/invites/{invite_id}",
    summary="Excluir Convite",
    description="Remove definitivamente um token de convite do sistema. Exige perfil de Superadmin."
)
def delete_invite(
    invite_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin)
):
    target_invite = db.query(Invite).filter(Invite.id == invite_id).first()
    if not target_invite:
        raise HTTPException(status_code=404, detail="Convite não encontrado.")

    db.delete(target_invite)
    db.commit()
    return {"message": "Convite excluído com sucesso."}

@router.post(
    "/invites/bulk-delete",
    summary="Excluir Convites em Lote",
    description="Remove múltiplos convites selecionados de uma única vez. Exige perfil de Superadmin."
)
def bulk_delete_invites(
    data: BulkDeleteRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin)
):
    if not data.ids:
        raise HTTPException(status_code=400, detail="Nenhum convite selecionado.")

    invites_to_delete = db.query(Invite).filter(Invite.id.in_(data.ids)).all()
    deleted_count = len(invites_to_delete)
    for inv in invites_to_delete:
        db.delete(inv)

    db.commit()
    return {"message": f"{deleted_count} convite(s) excluído(s) com sucesso.", "deleted_count": deleted_count}

@router.get(
    "/invites/validate",
    response_model=InviteValidateResponse,
    summary="Validar Token de Convite",
    description="Valida se o token de convite de cadastro é válido, não expirou e ainda não foi utilizado."
)
def validate_invite(token: str, db: Session = Depends(get_db)):
    invite = db.query(Invite).filter(Invite.token == token).first()
    if not invite:
        return InviteValidateResponse(valid=False, detail="Convite não encontrado.")
    if invite.is_used:
        return InviteValidateResponse(valid=False, already_used=True, used_by_email=invite.used_by_email, detail="Este convite já foi utilizado.")
    
    if invite.expires_at is not None:
        now = datetime.now(timezone.utc)
        expires_at = invite.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
            
        if now > expires_at:
            return InviteValidateResponse(valid=False, is_expired=True, detail="Este convite expirou.")

    return InviteValidateResponse(valid=True, role=invite.role)

invites_router = APIRouter(prefix="/invites", tags=["Convites"])
invites_router.add_api_route("", create_invite, methods=["POST"], response_model=InviteResponse, status_code=status.HTTP_201_CREATED)
invites_router.add_api_route("", list_invites, methods=["GET"], response_model=List[InviteResponse])
invites_router.add_api_route("/{invite_id}", delete_invite, methods=["DELETE"])
invites_router.add_api_route("/bulk-delete", bulk_delete_invites, methods=["POST"])
invites_router.add_api_route("/validate", validate_invite, methods=["GET"], response_model=InviteValidateResponse)

@router.post("/register", response_model=RegisterInitiateResponse, status_code=status.HTTP_200_OK, summary="Iniciar Cadastro com Convite")
async def register_user(request: Request, data: RegisterWithInvite, db: Session = Depends(get_db)):
    invite = db.query(Invite).filter(Invite.token == data.token).first()
    if not invite:
        raise HTTPException(status_code=400, detail="Convite não encontrado.")
    if invite.is_used:
        raise HTTPException(status_code=400, detail="Este convite já foi utilizado.")
    
    if invite.expires_at is not None:
        now = datetime.now(timezone.utc)
        expires_at = invite.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if now > expires_at:
            raise HTTPException(status_code=400, detail="Este convite expirou.")

    if data.password_confirm is not None and data.password != data.password_confirm:
        raise HTTPException(
            status_code=400,
            detail="As senhas digitadas não coincidem."
        )

    existing_user = db.query(User).filter(User.email == data.email).first()
    if existing_user:
        raise HTTPException(
            status_code=400,
            detail="Já existe um usuário cadastrado com este e-mail."
        )

    from app.services.registration_verification_service import initiate_email_verification
    await initiate_email_verification(
        db,
        email=data.email,
        name=data.name,
        password=data.password,
        role=invite.role,
        phone=data.phone,
        invite_token=data.token,
        request=request,
    )

    return RegisterInitiateResponse(
        message="Link de confirmação enviado para o seu e-mail.",
        email=data.email,
        requires_verification=True
    )

@router.post("/register/verify", response_model=UserResponse, status_code=status.HTTP_201_CREATED, summary="Confirmar Código OTP e Criar Conta")
def verify_registration(data: VerifyCodeRequest, db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    verification = (
        db.query(RegistrationVerification)
        .filter(
            RegistrationVerification.email == data.email,
            RegistrationVerification.is_used == False
        )
        .order_by(RegistrationVerification.id.desc())
        .first()
    )

    if not verification:
        raise HTTPException(status_code=400, detail="Solicitação de verificação não encontrada.")

    exp = verification.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if now > exp:
        raise HTTPException(status_code=400, detail="O código de verificação expirou. Solicite um novo.")

    if (verification.attempts or 0) >= 5:
        raise HTTPException(status_code=400, detail="Número de tentativas excedido. Solicite um novo código.")

    if verification.code != data.code.strip():
        verification.attempts = (verification.attempts or 0) + 1
        db.commit()
        raise HTTPException(status_code=400, detail="Código de verificação inválido.")

    # Valida convite novamente
    invite = db.query(Invite).filter(Invite.token == verification.invite_token).first()
    if not invite or invite.is_used:
        raise HTTPException(status_code=400, detail="O convite associado já foi utilizado ou é inválido.")

    # Verifica se usuário já foi cadastrado
    existing = db.query(User).filter(User.email == verification.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="Usuário já cadastrado.")

    # Cria o novo usuário
    new_user = User(
        email=verification.email,
        name=verification.name,
        phone=verification.phone,
        hashed_password=verification.hashed_password,
        role=verification.role,
        is_active=True
    )
    db.add(new_user)
    verification.is_used = True
    invite.is_used = True
    invite.used_by_email = verification.email
    db.flush()

    # Se o convite continha cursos liberados, vincula-os ao novo aluno com seus respectivos prazos
    if invite.allowed_course_ids:
        _, c_access = _parse_invite_courses(invite.allowed_course_ids)
        seen_cids = set()
        for item in c_access:
            if item.course_id in seen_cids:
                continue
            seen_cids.add(item.course_id)
            dur = item.access_duration or "lifetime"
            exp = calculate_course_expiration(dur, now)
            db.add(UserCourse(
                user_id=new_user.id,
                course_id=item.course_id,
                access_duration=dur,
                expires_at=exp
            ))
        grant_bundle_access_for_user(db, new_user.id, list(seen_cids))

    db.commit()
    db.refresh(new_user)

    if new_user.role in ("aluno", "user"):
        try:
            from app.services.funnel_service import dispatch_student_created_funnels
            dispatch_student_created_funnels(db, new_user.id)
        except Exception as fn_err:
            logger.error(f"[VerifyRegistration] Falha ao acionar funis para aluno #{new_user.id}: {fn_err}")

    assigned_ucs = db.query(UserCourse).filter(UserCourse.user_id == new_user.id).all()
    res = UserResponse.model_validate(new_user)
    res.course_ids = [uc.course_id for uc in assigned_ucs]
    res.course_access = [
        CourseAccessItem(
            course_id=uc.course_id,
            access_duration=uc.access_duration or "lifetime",
            expires_at=uc.expires_at
        )
        for uc in assigned_ucs
    ]
    return res

@router.post("/register/resend-code", summary="Reenviar E-mail de Confirmação de Cadastro")
async def resend_registration_code(request: Request, data: ResendCodeRequest, db: Session = Depends(get_db)):
    from app.services.registration_verification_service import resend_email_verification
    await resend_email_verification(
        db,
        email=data.email,
        invite_token=data.invite_token,
        request=request,
    )
    return {"message": "Novo e-mail de confirmação enviado com sucesso."}
