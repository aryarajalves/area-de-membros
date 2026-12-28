import json
import secrets
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.api.v1.endpoints.users_deps import get_current_user, require_admin_or_superadmin
from app.core.database import get_db
from app.core.logger import logger
from app.models.course import UserCourse
from app.models.user import Invite, InviteRedemption, RegistrationVerification, User
from app.schemas.user import (
    BulkDeleteRequest,
    ClaimInviteRequest,
    ClaimInviteResponse,
    CourseAccessItem,
    InviteCreate,
    InviteResponse,
    InviteValidateResponse,
    PaginatedInvitesResponse,
    RegisterInitiateResponse,
    RegisterWithInvite,
    ResendCodeRequest,
    UserResponse,
    VerifyCodeRequest,
)
from app.services.course_access_utils import _parse_invite_courses, calculate_course_expiration
from app.services.course_bundle_service import grant_bundle_access_for_user
from app.services.invite_service import (
    claim_invite_for_existing_user,
    grant_invite_courses_to_user,
    is_invite_collective,
    is_invite_exhausted,
    is_invite_expired,
    record_invite_use,
)

router = APIRouter()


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

    normalized_max_uses = 0 if (invite_in.max_uses is None or invite_in.max_uses <= 0) else int(invite_in.max_uses)
    allow_existing = bool(invite_in.allow_existing_users) if invite_in.role == "aluno" else False

    invite = Invite(
        token=token,
        role=invite_in.role,
        expires_at=expires_at,
        is_used=False,
        allowed_course_ids=allowed_courses_json,
        max_uses=normalized_max_uses,
        uses_count=0,
        allow_existing_users=allow_existing,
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

    db.query(InviteRedemption).filter(InviteRedemption.invite_id == target_invite.id).delete(synchronize_session=False)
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

    db.query(InviteRedemption).filter(InviteRedemption.invite_id.in_(data.ids)).delete(synchronize_session=False)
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

    collective = is_invite_collective(invite)
    allow_existing = bool(getattr(invite, "allow_existing_users", False))
    max_uses = getattr(invite, "max_uses", 1)
    uses_count = getattr(invite, "uses_count", 0) or 0

    if is_invite_exhausted(invite):
        return InviteValidateResponse(
            valid=False,
            already_used=True,
            used_by_email=None if collective else invite.used_by_email,
            max_uses=max_uses,
            uses_count=uses_count,
            allow_existing_users=allow_existing,
            is_collective=collective,
            detail="Este convite atingiu o limite máximo de usos." if collective else "Este convite já foi utilizado.",
        )

    if is_invite_expired(invite):
        return InviteValidateResponse(
            valid=False,
            is_expired=True,
            max_uses=max_uses,
            uses_count=uses_count,
            allow_existing_users=allow_existing,
            is_collective=collective,
            detail="Este convite expirou.",
        )

    return InviteValidateResponse(
        valid=True,
        role=invite.role,
        max_uses=max_uses,
        uses_count=uses_count,
        allow_existing_users=allow_existing,
        is_collective=collective,
    )


@router.post(
    "/invites/claim",
    response_model=ClaimInviteResponse,
    summary="Resgatar Cursos de Convite com Conta Existente",
    description="Libera os cursos de um convite para o usuário já autenticado quando o convite permite contas existentes.",
)
def claim_invite(
    data: ClaimInviteRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return claim_invite_for_existing_user(db, data.token, current_user)


invites_router = APIRouter(prefix="/invites", tags=["Convites"])
invites_router.add_api_route("", create_invite, methods=["POST"], response_model=InviteResponse, status_code=status.HTTP_201_CREATED)
invites_router.add_api_route("", list_invites, methods=["GET"], response_model=PaginatedInvitesResponse)
invites_router.add_api_route("/{invite_id}", delete_invite, methods=["DELETE"])
invites_router.add_api_route("/bulk-delete", bulk_delete_invites, methods=["POST"])
invites_router.add_api_route("/validate", validate_invite, methods=["GET"], response_model=InviteValidateResponse)
invites_router.add_api_route("/claim", claim_invite, methods=["POST"], response_model=ClaimInviteResponse)


@router.post("/register", response_model=RegisterInitiateResponse, status_code=status.HTTP_200_OK, summary="Iniciar Cadastro com Convite")
async def register_user(request: Request, data: RegisterWithInvite, db: Session = Depends(get_db)):
    invite = db.query(Invite).filter(Invite.token == data.token).first()
    if not invite:
        raise HTTPException(status_code=400, detail="Convite não encontrado.")
    if is_invite_exhausted(invite):
        raise HTTPException(status_code=400, detail="Este convite já atingiu o limite máximo de usos.")

    if is_invite_expired(invite):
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

    invite = db.query(Invite).filter(Invite.token == verification.invite_token).first()
    if not invite or is_invite_exhausted(invite):
        raise HTTPException(status_code=400, detail="O convite associado já foi utilizado ou é inválido.")

    existing = db.query(User).filter(User.email == verification.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="Usuário já cadastrado.")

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
    db.flush()

    record_invite_use(db, invite, new_user)
    grant_invite_courses_to_user(db, new_user, invite, now)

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
