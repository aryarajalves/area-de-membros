"""Endpoints de Gestão Centralizada de Comentários das Aulas e Listagem de Curtidas (Admin/Superadmin)."""
import math
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import exists, func, or_
from sqlalchemy.orm import Session, aliased

from app.api.v1.endpoints.users_deps import require_admin_or_superadmin
from app.core.database import get_db
from app.models.course import Course, Lesson, LessonComment, LessonCommentLike, Module, utc_now
from app.models.user import User


class CommentAdminReadPayload(BaseModel):
    is_read: bool

router = APIRouter(prefix="/courses/comments", tags=["Gestão de Comentários"])


@router.get("/manage")
def list_managed_course_comments(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    course_id: Optional[int] = Query(None),
    status: Optional[str] = Query("all"),
    search: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin),
):
    """Lista paginada de comentários raiz das aulas para gestão centralizada (Admin/Superadmin)."""
    ReplyAlias = aliased(LessonComment)
    has_reply_expr = exists().where(ReplyAlias.parent_id == LessonComment.id)

    base_query = (
        db.query(LessonComment, User, Lesson, Module, Course)
        .join(User, User.id == LessonComment.user_id)
        .join(Lesson, Lesson.id == LessonComment.lesson_id)
        .join(Module, Module.id == Lesson.module_id)
        .join(Course, Course.id == Module.course_id)
        .filter(LessonComment.parent_id.is_(None))
    )

    if course_id is not None:
        base_query = base_query.filter(Course.id == course_id)

    if status == "unanswered":
        base_query = base_query.filter(~has_reply_expr)
    elif status == "answered":
        base_query = base_query.filter(has_reply_expr)
    elif status == "unread":
        base_query = base_query.filter(LessonComment.is_read_by_admin == False)
    elif status == "read":
        base_query = base_query.filter(LessonComment.is_read_by_admin == True)

    if search and search.strip():
        term = f"%{search.strip()}%"
        base_query = base_query.filter(
            or_(
                LessonComment.content.ilike(term),
                User.name.ilike(term),
                User.email.ilike(term),
                Lesson.title.ilike(term),
            )
        )

    total = base_query.count()
    total_pages = max(1, math.ceil(total / limit))

    rows = (
        base_query.order_by(LessonComment.created_at.desc(), LessonComment.id.desc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )

    comment_ids = [c.id for c, _, _, _, _ in rows]

    # Carrega respostas e contagens de curtidas em lote (sem N+1)
    replies_by_parent: Dict[int, List[dict]] = {}
    likes_map: Dict[int, int] = {}
    liked_by_me_set = set()

    if comment_ids:
        reply_rows = (
            db.query(LessonComment, User)
            .join(User, User.id == LessonComment.user_id)
            .filter(LessonComment.parent_id.in_(comment_ids))
            .order_by(LessonComment.created_at.asc(), LessonComment.id.asc())
            .all()
        )
        for rep, rep_user in reply_rows:
            replies_by_parent.setdefault(rep.parent_id, []).append({
                "id": rep.id,
                "content": rep.content,
                "user_id": rep_user.id,
                "user_name": rep_user.name,
                "user_role": rep_user.role,
                "created_at": rep.created_at.isoformat() if rep.created_at else None,
            })

        like_counts = (
            db.query(LessonCommentLike.comment_id, func.count(LessonCommentLike.id))
            .filter(LessonCommentLike.comment_id.in_(comment_ids))
            .group_by(LessonCommentLike.comment_id)
            .all()
        )
        likes_map = {cid: int(cnt) for cid, cnt in like_counts}

        my_likes = (
            db.query(LessonCommentLike.comment_id)
            .filter(
                LessonCommentLike.comment_id.in_(comment_ids),
                LessonCommentLike.user_id == current_user.id,
            )
            .all()
        )
        liked_by_me_set = {cid for (cid,) in my_likes}

    items = []
    for c, u, l, m, co in rows:
        reps = replies_by_parent.get(c.id, [])
        items.append({
            "id": c.id,
            "content": c.content,
            "created_at": c.created_at.isoformat() if c.created_at else None,
            "course_id": co.id,
            "course_title": co.title,
            "module_id": m.id,
            "module_title": m.title,
            "lesson_id": l.id,
            "lesson_title": l.title,
            "user_id": u.id,
            "user_name": u.name,
            "user_email": u.email,
            "user_role": u.role,
            "user_avatar": u.avatar_url,
            "likes_count": likes_map.get(c.id, 0),
            "liked_by_me": c.id in liked_by_me_set,
            "is_read_by_admin": bool(c.is_read_by_admin),
            "read_at": c.read_at.isoformat() if c.read_at else None,
            "replies_count": len(reps),
            "replies": reps,
        })

    return {
        "items": items,
        "total": total,
        "page": page,
        "limit": limit,
        "total_pages": total_pages,
    }


@router.get("/{comment_id}/likes")
def list_comment_likes_users(
    comment_id: int,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin),
):
    """Lista paginada dos usuários que curtiram um comentário (Admin/Superadmin)."""
    exists_comment = db.query(LessonComment.id).filter(LessonComment.id == comment_id).first()
    if not exists_comment:
        raise HTTPException(status_code=404, detail="Comentário não encontrado.")

    query = (
        db.query(LessonCommentLike, User)
        .join(User, User.id == LessonCommentLike.user_id)
        .filter(LessonCommentLike.comment_id == comment_id)
    )
    total = query.count()
    total_pages = max(1, math.ceil(total / limit))
    rows = (
        query.order_by(LessonCommentLike.created_at.desc(), LessonCommentLike.id.desc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )
    return {
        "items": [
            {
                "id": lk.id,
                "user_id": u.id,
                "user_name": u.name,
                "user_email": u.email,
                "user_avatar": u.avatar_url,
                "created_at": lk.created_at.isoformat() if lk.created_at else None,
            }
            for lk, u in rows
        ],
        "total": total,
        "page": page,
        "limit": limit,
        "total_pages": total_pages,
    }


@router.patch("/{comment_id}/read")
def toggle_comment_admin_read(
    comment_id: int,
    payload: CommentAdminReadPayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin),
):
    """Marca ou desmarca um comentário raiz de aula como lido globalmente pela administração."""
    comment = db.query(LessonComment).filter(
        LessonComment.id == comment_id,
        LessonComment.parent_id.is_(None),
    ).first()
    if not comment:
        raise HTTPException(status_code=404, detail="Comentário não encontrado.")

    comment.is_read_by_admin = bool(payload.is_read)
    if payload.is_read:
        comment.read_at = utc_now()
        comment.read_by_user_id = current_user.id
    else:
        comment.read_at = None
        comment.read_by_user_id = None

    db.commit()
    db.refresh(comment)
    return {
        "id": comment.id,
        "is_read_by_admin": bool(comment.is_read_by_admin),
        "read_at": comment.read_at.isoformat() if comment.read_at else None,
    }
