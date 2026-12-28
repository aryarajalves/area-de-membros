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
from app.models.course import UserCourse, UserCourseBlock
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

from app.api.v1.endpoints.users_deps import (
    get_current_user,
    require_admin_or_superadmin,
    require_superadmin,
)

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
    locked_only: bool = Query(False, description="Filtrar apenas usuários com login bloqueado temporariamente"),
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
        locked_only=locked_only,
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
        cleaned_name = user_update.name.strip()
        if len(cleaned_name) < 2:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="O nome deve ter no mínimo 2 caracteres."
            )
        target_user.name = cleaned_name
    if user_update.email is not None:
        cleaned_email = user_update.email.strip().lower()
        if cleaned_email != (target_user.email or "").lower():
            duplicate = (
                db.query(User)
                .filter(func.lower(User.email) == cleaned_email, User.id != user_id)
                .first()
            )
            if duplicate:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Este e-mail já está em uso por outro usuário."
                )
            old_email = target_user.email
            target_user.email = cleaned_email
            logger.info(
                f"[UserUpdate] E-mail do usuário #{user_id} alterado de {old_email} para {cleaned_email} "
                f"por {current_user.email} (ID: {current_user.id})."
            )
    if user_update.phone is not None:
        cleaned_phone = user_update.phone.strip()
        target_user.phone = cleaned_phone if cleaned_phone else None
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

    # Atualiza bloqueios individuais de cursos para este usuário (ex: cursos gratuitos bloqueados)
    if user_update.blocked_course_ids is not None:
        db.query(UserCourseBlock).filter(UserCourseBlock.user_id == user_id).delete()
        if normalized_role == "aluno":
            seen_blocked = set()
            for bcid in user_update.blocked_course_ids:
                if bcid and bcid not in seen_blocked:
                    seen_blocked.add(bcid)
                    db.add(UserCourseBlock(user_id=user_id, course_id=bcid))
            logger.info(
                f"[UserUpdate] Bloqueios individuais de cursos do usuário #{user_id} atualizados "
                f"({len(seen_blocked)} bloqueado(s)) por {current_user.email} (ID: {current_user.id})."
            )

    db.commit()
    db.refresh(target_user)

    updated_ucs = db.query(UserCourse).filter(UserCourse.user_id == user_id).all()
    updated_blocks = db.query(UserCourseBlock).filter(UserCourseBlock.user_id == user_id).all()
    blocked_ids = [b.course_id for b in updated_blocks]
    if (
        user_update.course_access is not None
        or user_update.course_ids is not None
        or user_update.blocked_course_ids is not None
    ):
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
    res.blocked_course_ids = blocked_ids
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
    "/users/{user_id}/unlock",
    summary="Desbloquear Conta de Usuário (Resetar Lockout de Login)",
    description="Remove o bloqueio temporário por excesso de tentativas incorretas de login e zera o contador de tentativas falhas. Exige perfil de Admin ou SuperAdmin."
)
def unlock_user_account(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin)
):
    target_user = db.query(User).filter(User.id == user_id).first()
    if not target_user:
        raise HTTPException(status_code=404, detail="Usuário não encontrado.")

    reset_failed_login(target_user, db)
    logger.info(
        f"[AUTH_SECURITY] Bloqueio de login do usuário {target_user.email} (ID: {target_user.id}) "
        f"resetado manualmente por {current_user.email} (ID: {current_user.id})."
    )
    return {
        "message": f"Bloqueio de login de {target_user.name} removido com sucesso.",
        "user_id": target_user.id,
        "is_login_locked": False,
    }

from app.api.v1.endpoints.users_password_reset import router as _password_reset_router
from app.api.v1.endpoints.users_invites import (
    format_time_remaining,
    invites_router,
    router as _invites_router,
)

router.include_router(_password_reset_router)
router.include_router(_invites_router)
