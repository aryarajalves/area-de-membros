"""
Serviço de Convites Coletivos (Reutilizáveis) e Resgate por Contas Existentes.
"""
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.logger import logger
from app.models.course import UserCourse
from app.models.user import Invite, InviteRedemption, User
from app.services.course_access import notify_user_course_access_updated
from app.services.course_access_utils import _parse_invite_courses, calculate_course_expiration
from app.services.course_bundle_service import grant_bundle_access_for_user


def is_invite_collective(invite: Invite) -> bool:
    """Retorna True se o convite suporta múltiplos usos (ilimitado ou max_uses > 1)."""
    max_uses = getattr(invite, "max_uses", 1)
    return max_uses is None or max_uses == 0 or max_uses > 1


def is_invite_exhausted(invite: Invite) -> bool:
    """Verifica se o convite atingiu o limite máximo de usos."""
    max_uses = getattr(invite, "max_uses", 1)
    uses_count = getattr(invite, "uses_count", 0) or 0
    if max_uses is None or max_uses == 0:
        return False
    if max_uses == 1:
        return bool(invite.is_used) or uses_count >= 1
    return uses_count >= max_uses or bool(invite.is_used)


def is_invite_expired(invite: Invite, now: Optional[datetime] = None) -> bool:
    """Verifica se o convite passou da data de expiração."""
    if invite.expires_at is None:
        return False
    ref_now = now or datetime.now(timezone.utc)
    exp = invite.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    return ref_now > exp


def record_invite_use(db: Session, invite: Invite, user: User) -> bool:
    """
    Registra o uso/resgate do convite por um usuário de forma idempotente.
    Retorna True se foi um novo uso registrado, False se este usuário já havia resgatado antes.
    """
    existing = (
        db.query(InviteRedemption)
        .filter(InviteRedemption.invite_id == invite.id, InviteRedemption.user_id == user.id)
        .first()
    )
    if existing:
        return False

    db.add(InviteRedemption(invite_id=invite.id, user_id=user.id))
    invite.uses_count = (invite.uses_count or 0) + 1
    invite.used_by_email = user.email

    max_uses = getattr(invite, "max_uses", 1)
    if max_uses is not None and max_uses > 0 and invite.uses_count >= max_uses:
        invite.is_used = True

    return True


def grant_invite_courses_to_user(db: Session, user: User, invite: Invite, now: datetime) -> List[int]:
    """
    Vincula os cursos (e combos) configurados no convite ao usuário.
    Se o usuário já possuir matrícula no curso, nunca encurta o prazo vigente (apenas promove ou estende).
    """
    if not invite.allowed_course_ids:
        return []

    _, c_access = _parse_invite_courses(invite.allowed_course_ids)
    seen_cids = set()
    granted_ids: List[int] = []

    for item in c_access:
        if item.course_id in seen_cids:
            continue
        seen_cids.add(item.course_id)
        dur = item.access_duration or "lifetime"
        new_exp = calculate_course_expiration(dur, now)

        existing_uc = (
            db.query(UserCourse)
            .filter(UserCourse.user_id == user.id, UserCourse.course_id == item.course_id)
            .first()
        )
        if existing_uc:
            # Se já é vitalício, mantém vitalício
            if existing_uc.expires_at is None:
                granted_ids.append(item.course_id)
                continue
            if new_exp is None:
                existing_uc.access_duration = "lifetime"
                existing_uc.expires_at = None
            else:
                curr_exp = existing_uc.expires_at
                if curr_exp.tzinfo is None:
                    curr_exp = curr_exp.replace(tzinfo=timezone.utc)
                if new_exp > curr_exp:
                    existing_uc.access_duration = dur
                    existing_uc.expires_at = new_exp
        else:
            db.add(UserCourse(
                user_id=user.id,
                course_id=item.course_id,
                access_duration=dur,
                expires_at=new_exp,
            ))
        granted_ids.append(item.course_id)

    if granted_ids:
        grant_bundle_access_for_user(db, user.id, granted_ids)

    return granted_ids


def claim_invite_for_existing_user(db: Session, invite_token: str, user: User) -> Dict[str, Any]:
    """
    Permite que um usuário já autenticado resgate os cursos de um convite
    quando `allow_existing_users=True`.
    """
    clean_token = (invite_token or "").strip()
    if not clean_token:
        raise HTTPException(status_code=400, detail="Token de convite não informado.")

    invite = db.query(Invite).filter(Invite.token == clean_token).first()
    if not invite:
        raise HTTPException(status_code=404, detail="Convite não encontrado.")

    if not getattr(invite, "allow_existing_users", False):
        raise HTTPException(
            status_code=403,
            detail="Este convite é exclusivo para novas contas e não libera acesso para contas já existentes.",
        )

    now = datetime.now(timezone.utc)
    if is_invite_expired(invite, now):
        raise HTTPException(status_code=400, detail="Este convite expirou.")

    already_redeemed = (
        db.query(InviteRedemption)
        .filter(InviteRedemption.invite_id == invite.id, InviteRedemption.user_id == user.id)
        .first()
        is not None
    )

    if not already_redeemed and is_invite_exhausted(invite):
        raise HTTPException(status_code=400, detail="Este convite atingiu o limite máximo de usos.")

    granted_ids = grant_invite_courses_to_user(db, user, invite, now)
    is_new_use = record_invite_use(db, invite, user)
    db.commit()

    if granted_ids:
        notify_user_course_access_updated(
            user.id,
            granted_ids,
            message="Novo curso liberado na sua conta pelo link de convite!",
        )

    logger.info(
        f"[InviteClaim] Usuário #{user.id} ({user.email}) resgatou convite #{invite.id} "
        f"(novo_uso={is_new_use}, cursos={granted_ids})."
    )

    return {
        "claimed": True,
        "already_claimed": already_redeemed,
        "course_ids": granted_ids,
        "message": (
            "Você já havia resgatado este convite — seu acesso está garantido!"
            if already_redeemed
            else "Acesso ao(s) curso(s) liberado com sucesso na sua conta!"
        ),
    }
