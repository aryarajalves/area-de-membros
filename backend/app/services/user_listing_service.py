import re
from datetime import datetime, timedelta, timezone
from math import ceil
from typing import Optional
from sqlalchemy import Integer, case, extract, func, or_, and_
from sqlalchemy.orm import Session

from app.core.logger import logger
from app.models.course import UserCourse, UserCourseBlock
from app.models.user import Invite, User
from app.schemas.user import (
    CourseAccessItem,
    InviteResponse,
    PaginatedInvitesResponse,
    PaginatedUsersResponse,
    UserResponse,
)


def _clean_phone_expr():
    """Remove caracteres não numéricos comuns de telefone de forma portátil (PostgreSQL e SQLite)."""
    expr = func.coalesce(User.phone, "")
    for ch in ("+", " ", "-", "(", ")", "."):
        expr = func.replace(expr, ch, "")
    return expr


def list_users_paginated(
    db: Session,
    page: int = 1,
    limit: int = 20,
    search: Optional[str] = None,
    role: Optional[str] = None,
    ddi: Optional[str] = None,
    ddd: Optional[str] = None,
    month: Optional[str] = None,
    date_str: Optional[str] = None,
    sort: str = "newest",
    locked_only: bool = False,
) -> PaginatedUsersResponse:
    """
    Lista usuários paginados no banco com filtros aplicados em SQL,
    ordenação determinística com desempate por id e carga de cursos apenas da página.
    """
    try:
        now_naive = datetime.now(timezone.utc).replace(tzinfo=None)
        locked_count = (
            db.query(User)
            .filter(User.locked_until.isnot(None), User.locked_until > now_naive)
            .count()
        )

        query = db.query(User)

        if locked_only:
            query = query.filter(User.locked_until.isnot(None), User.locked_until > now_naive)

        # 1. Filtro de perfil
        if role == "aluno_interno":
            query = query.filter(User.role == "aluno", User.is_internal_student == True)
        elif role == "aluno":
            query = query.filter(
                User.role == "aluno",
                or_(User.is_internal_student == False, User.is_internal_student.is_(None)),
            )
        elif role and role != "all":
            query = query.filter(User.role == role)

        clean_phone = _clean_phone_expr()

        # 2. Busca textual (nome, e-mail ou telefone)
        if search and search.strip():
            term = search.strip()
            pattern = f"%{term}%"
            digits = re.sub(r"\D", "", term)
            search_clauses = [
                User.name.ilike(pattern),
                User.email.ilike(pattern),
                User.phone.ilike(pattern),
            ]
            if digits:
                search_clauses.append(clean_phone.like(f"%{digits}%"))
            query = query.filter(or_(*search_clauses))

        # 3. Filtro de DDI
        if ddi and ddi != "all":
            ddi_clean = ddi.strip()
            if ddi_clean == "+55":
                query = query.filter(
                    or_(
                        User.phone.like("+55%"),
                        and_(~User.phone.like("+%"), func.length(clean_phone) >= 10),
                    )
                )
            else:
                query = query.filter(User.phone.like(f"{ddi_clean}%"))

        # 4. Filtro de DDD
        if ddd and ddd.strip():
            clean_ddd = re.sub(r"\D", "", ddd)
            if clean_ddd:
                query = query.filter(
                    or_(
                        clean_phone.like(f"55{clean_ddd}%"),
                        clean_phone.like(f"{clean_ddd}%"),
                        User.phone.ilike(f"%({clean_ddd})%"),
                        User.phone.ilike(f"% {clean_ddd} %"),
                    )
                )

        # 5. Filtro por mês de criação
        if month and month != "all":
            try:
                month_num = int(month)
                if 1 <= month_num <= 12:
                    dialect = db.bind.dialect.name if db.bind is not None else "postgresql"
                    if dialect == "sqlite":
                        query = query.filter(
                            func.cast(func.strftime("%m", User.created_at), Integer) == month_num
                        )
                    else:
                        query = query.filter(extract("month", User.created_at) == month_num)
            except ValueError:
                pass

        # 6. Filtro por data específica (YYYY-MM-DD)
        if date_str and date_str.strip():
            try:
                day_start = datetime.strptime(date_str.strip(), "%Y-%m-%d")
                day_end = day_start + timedelta(days=1)
                query = query.filter(User.created_at >= day_start, User.created_at < day_end)
            except ValueError:
                pass

        # 7. Ordenação determinística (Super Admin sempre primeiro, depois data e desempate por id)
        superadmin_first = case((User.role == "superadmin", 0), else_=1)
        if sort == "oldest":
            query = query.order_by(superadmin_first.asc(), User.created_at.asc(), User.id.asc())
        else:
            query = query.order_by(superadmin_first.asc(), User.created_at.desc(), User.id.desc())

        total = query.count()
        safe_limit = max(1, min(limit, 100))
        total_pages = max(1, ceil(total / safe_limit))
        safe_page = max(1, min(page, total_pages))

        users = query.offset((safe_page - 1) * safe_limit).limit(safe_limit).all()

        # Carrega UserCourse e UserCourseBlock apenas para os usuários desta página
        page_user_ids = [u.id for u in users]
        courses_map = {}
        access_map = {}
        blocked_map = {}
        if page_user_ids:
            user_courses = (
                db.query(UserCourse)
                .filter(UserCourse.user_id.in_(page_user_ids))
                .all()
            )
            for uc in user_courses:
                courses_map.setdefault(uc.user_id, []).append(uc.course_id)
                access_map.setdefault(uc.user_id, []).append(
                    CourseAccessItem(
                        course_id=uc.course_id,
                        access_duration=uc.access_duration or "lifetime",
                        expires_at=uc.expires_at,
                    )
                )
            user_blocks = (
                db.query(UserCourseBlock)
                .filter(UserCourseBlock.user_id.in_(page_user_ids))
                .all()
            )
            for ub in user_blocks:
                blocked_map.setdefault(ub.user_id, []).append(ub.course_id)

        from app.services.presence_service import get_online_user_ids
        from app.services.auth_security_service import check_account_lockout

        online_ids = get_online_user_ids()
        items = []
        for u in users:
            res = UserResponse.model_validate(u)
            res.is_online = u.id in online_ids
            res.last_seen_at = u.last_seen_at
            remaining_lock_minutes = check_account_lockout(u, db=None)
            res.is_login_locked = remaining_lock_minutes is not None
            res.lockout_remaining_minutes = remaining_lock_minutes or 0
            res.locked_until = u.locked_until if remaining_lock_minutes is not None else None
            res.failed_login_attempts = u.failed_login_attempts or 0
            res.course_ids = courses_map.get(u.id, [])
            res.course_access = access_map.get(u.id, [])
            res.blocked_course_ids = blocked_map.get(u.id, [])
            items.append(res)

        return PaginatedUsersResponse(
            items=items,
            total=total,
            page=safe_page,
            limit=safe_limit,
            total_pages=total_pages,
            locked_count=locked_count,
        )
    except Exception as exc:
        logger.error(f"Erro ao listar usuários paginados: {exc}")
        raise


def list_invites_paginated(
    db: Session,
    page: int = 1,
    limit: int = 20,
    status_filter: Optional[str] = None,
    parse_invite_courses_fn=None,
    format_time_remaining_fn=None,
) -> PaginatedInvitesResponse:
    """Lista convites paginados no banco com filtro de status em SQL."""
    try:
        query = db.query(Invite)
        now = datetime.now(timezone.utc)

        if status_filter == "used":
            query = query.filter(Invite.is_used == True)
        elif status_filter == "expired":
            query = query.filter(
                Invite.is_used == False,
                Invite.expires_at.isnot(None),
                Invite.expires_at < now,
            )
        elif status_filter == "pending":
            query = query.filter(
                Invite.is_used == False,
                or_(Invite.expires_at.is_(None), Invite.expires_at >= now),
            )

        query = query.order_by(Invite.id.desc())

        total = query.count()
        safe_limit = max(1, min(limit, 100))
        total_pages = max(1, ceil(total / safe_limit))
        safe_page = max(1, min(page, total_pages))

        invites = query.offset((safe_page - 1) * safe_limit).limit(safe_limit).all()

        items = []
        for inv in invites:
            if inv.expires_at is None:
                is_expired = False
                time_rem = "Indefinido"
            else:
                exp = inv.expires_at
                if exp.tzinfo is None:
                    exp = exp.replace(tzinfo=timezone.utc)
                is_expired = now > exp
                time_rem = format_time_remaining_fn(inv.expires_at) if format_time_remaining_fn else ""

            c_ids, c_access = parse_invite_courses_fn(inv.allowed_course_ids) if parse_invite_courses_fn else ([], [])

            inv_dto = InviteResponse.model_validate(inv)
            inv_dto.invite_url = f"/register?token={inv.token}"
            inv_dto.is_expired = is_expired
            inv_dto.time_remaining = time_rem
            inv_dto.allowed_course_ids = c_ids
            inv_dto.course_access = c_access
            items.append(inv_dto)

        return PaginatedInvitesResponse(
            items=items,
            total=total,
            page=safe_page,
            limit=safe_limit,
            total_pages=total_pages,
        )
    except Exception as exc:
        logger.error(f"Erro ao listar convites paginados: {exc}")
        raise
