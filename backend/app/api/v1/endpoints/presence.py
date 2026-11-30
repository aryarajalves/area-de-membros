from math import ceil
from typing import Dict, Any, List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import case, func, or_
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.api.v1.endpoints.users import get_current_user, require_admin_or_superadmin
from app.models.user import User
from app.services.presence_service import (
    get_online_user_ids,
    get_online_summary,
    mark_user_activity,
    is_user_online,
)

router = APIRouter(tags=["Presença e Status Online"])


@router.get(
    "/stats",
    summary="Estatísticas de Usuários Online",
    description="Retorna a contagem de usuários online agrupados por perfis (Total, Super Admins, Admins, Alunos)."
)
def get_presence_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Dict[str, int]:
    return get_online_summary(db=db)


@router.get(
    "/online-ids",
    summary="Lista de IDs de Usuários Online",
    description="Retorna a lista de IDs de usuários atualmente com conexão ativa."
)
def list_online_user_ids(
    current_user: User = Depends(get_current_user)
) -> List[int]:
    return list(get_online_user_ids())


@router.get(
    "/online-users",
    summary="Listar Contatos Online na Comunidade",
    description="Retorna de forma paginada os dados dos usuários conectados em tempo real (exclusivo para Admin e Super Admin)."
)
def list_online_users_details(
    page: int = Query(1, ge=1, description="Página atual"),
    limit: int = Query(20, ge=1, le=100, description="Itens por página (máx 100)"),
    search: Optional[str] = Query(None, description="Busca por nome ou e-mail"),
    role: Optional[str] = Query("all", description="'all', 'aluno' ou 'team'"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin),
) -> Dict[str, Any]:
    online_ids = list(get_online_user_ids())
    empty_summary = {
        "total_online": 0,
        "superadmins_online": 0,
        "admins_online": 0,
        "students_online": 0,
    }
    if not online_ids:
        return {
            "items": [],
            "total": 0,
            "page": 1,
            "limit": limit,
            "total_pages": 1,
            "summary": empty_summary,
        }

    # Sumário agregado diretamente no SQL (sem carregar todos os registros em memória)
    role_counts = (
        db.query(User.role, func.count(User.id))
        .filter(User.id.in_(online_ids), User.is_active == True)
        .group_by(User.role)
        .all()
    )
    summary = dict(empty_summary)
    for r_name, cnt in role_counts:
        summary["total_online"] += cnt
        if r_name == "superadmin":
            summary["superadmins_online"] += cnt
        elif r_name == "admin":
            summary["admins_online"] += cnt
        elif r_name in ("aluno", "user"):
            summary["students_online"] += cnt

    query = db.query(User).filter(User.id.in_(online_ids), User.is_active == True)
    if role == "aluno":
        query = query.filter(User.role.in_(["aluno", "user"]))
    elif role == "team":
        query = query.filter(User.role.in_(["admin", "superadmin"]))

    if search and search.strip():
        pat = f"%{search.strip()}%"
        query = query.filter(or_(User.name.ilike(pat), User.email.ilike(pat)))

    total = query.count()
    total_pages = max(1, ceil(total / limit))
    safe_page = max(1, min(page, total_pages))

    role_order = case(
        (User.role == "superadmin", 0),
        (User.role == "admin", 1),
        (User.role == "aluno", 2),
        else_=3,
    )
    users = (
        query
        .order_by(
            role_order,
            func.lower(func.coalesce(User.name, User.email)),
            User.id.asc(),
        )
        .offset((safe_page - 1) * limit)
        .limit(limit)
        .all()
    )

    items = [
        {
            "id": u.id,
            "name": u.name or u.email,
            "email": u.email,
            "role": u.role,
            "avatar_url": getattr(u, "avatar_url", None),
            "last_seen_at": u.last_seen_at,
        }
        for u in users
    ]

    return {
        "items": items,
        "total": total,
        "page": safe_page,
        "limit": limit,
        "total_pages": total_pages,
        "summary": summary,
    }


@router.post(
    "/heartbeat",
    summary="Sinal de Atividade / Heartbeat",
    description="Atualiza o timestamp `last_seen_at` do usuário autenticado."
)
def presence_heartbeat(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Dict[str, Any]:
    last_seen = mark_user_activity(db, current_user.id)
    return {
        "status": "ok",
        "user_id": current_user.id,
        "is_online": True,
        "last_seen_at": last_seen,
    }
