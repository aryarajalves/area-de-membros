from typing import Optional
from sqlalchemy.orm import Session
from sqlalchemy import func, or_, and_

from app.models.course import LessonComment, LessonCommentLike, LessonVideo
from app.schemas.course import PaginatedLessonCommentsResponse


def list_paginated_lesson_comments(
    db: Session,
    lesson_id: int,
    current_user_id: int,
    page: int = 1,
    limit: int = 20,
    target_comment_id: Optional[int] = None,
    video_id: Optional[int] = None,
) -> PaginatedLessonCommentsResponse:
    """Lista comentários raiz da aula com paginação no banco, desempate determinístico e resolução de página alvo."""
    base_query = db.query(LessonComment).filter(
        LessonComment.lesson_id == lesson_id,
        LessonComment.parent_id.is_(None),
    )
    if video_id is not None:
        lesson_videos = (
            db.query(LessonVideo.id)
            .filter(LessonVideo.lesson_id == lesson_id)
            .order_by(LessonVideo.order_index.asc(), LessonVideo.id.asc())
            .all()
        )
        known_video_ids = [row[0] for row in lesson_videos]
        is_first_part = (not known_video_ids) or (known_video_ids[0] == video_id)
        if is_first_part:
            base_query = base_query.filter(
                or_(
                    LessonComment.video_id == video_id,
                    LessonComment.video_id.is_(None),
                    ~LessonComment.video_id.in_(known_video_ids) if known_video_ids else False,
                )
            )
        else:
            base_query = base_query.filter(LessonComment.video_id == video_id)

    total = base_query.count()
    total_pages = max(1, (total + limit - 1) // limit)
    effective_page = min(page, total_pages) if total > 0 else 1

    if target_comment_id is not None:
        target = db.query(LessonComment).filter(
            LessonComment.id == target_comment_id,
            LessonComment.lesson_id == lesson_id,
        ).first()
        if target:
            root_id = target.parent_id if target.parent_id else target.id
            root_comment = base_query.filter(LessonComment.id == root_id).first()
            if root_comment:
                before_count = base_query.filter(
                    or_(
                        LessonComment.created_at < root_comment.created_at,
                        and_(
                            LessonComment.created_at == root_comment.created_at,
                            LessonComment.id < root_comment.id,
                        ),
                    )
                ).count()
                effective_page = (before_count // limit) + 1

    comments = (
        base_query.order_by(LessonComment.created_at.asc(), LessonComment.id.asc())
        .offset((effective_page - 1) * limit)
        .limit(limit)
        .all()
    )

    all_comment_ids = []
    for c in comments:
        all_comment_ids.append(c.id)
        for r in (c.replies or []):
            all_comment_ids.append(r.id)

    user_liked_set = set()
    likes_count_map = {}
    if all_comment_ids:
        user_likes = db.query(LessonCommentLike.comment_id).filter(
            LessonCommentLike.comment_id.in_(all_comment_ids),
            LessonCommentLike.user_id == current_user_id,
        ).all()
        user_liked_set = {row[0] for row in user_likes}

        counts = (
            db.query(
                LessonCommentLike.comment_id,
                func.count(LessonCommentLike.id),
            )
            .filter(LessonCommentLike.comment_id.in_(all_comment_ids))
            .group_by(LessonCommentLike.comment_id)
            .all()
        )
        likes_count_map = {row[0]: row[1] for row in counts}

    for c in comments:
        c.likes_count = likes_count_map.get(c.id, 0)
        c.liked_by_me = c.id in user_liked_set
        for r in (c.replies or []):
            r.likes_count = likes_count_map.get(r.id, 0)
            r.liked_by_me = r.id in user_liked_set

    return PaginatedLessonCommentsResponse(
        items=comments,
        total=total,
        page=effective_page,
        limit=limit,
        total_pages=total_pages,
    )
