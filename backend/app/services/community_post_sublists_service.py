from sqlalchemy.orm import Session, joinedload

from app.models.community_feed import CommunityPostLike, CommunityPostComment
from app.schemas.community_feed import (
    CommunityLikeUserOut,
    PaginatedCommunityLikesResponse,
    PaginatedCommunityCommentsResponse,
)
from app.services.community_feed_service import format_comment
from app.services.user_block_service import get_blocked_user_ids


def list_paginated_post_likes(
    db: Session,
    post_id: int,
    page: int = 1,
    limit: int = 20,
) -> PaginatedCommunityLikesResponse:
    """Lista curtidas de uma publicação do feed com paginação no banco e ordenação determinística."""
    base_query = db.query(CommunityPostLike).filter(CommunityPostLike.post_id == post_id)
    total = base_query.count()
    total_pages = max(1, (total + limit - 1) // limit)

    likes = (
        base_query.options(joinedload(CommunityPostLike.user))
        .order_by(CommunityPostLike.created_at.desc(), CommunityPostLike.id.desc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )

    items = [
        CommunityLikeUserOut(
            user_id=like.user.id,
            name=like.user.name,
            avatar_url=like.user.avatar_url,
            role=like.user.role,
            created_at=like.created_at,
        )
        for like in likes
        if like.user
    ]
    return PaginatedCommunityLikesResponse(
        items=items,
        total=total,
        page=page,
        limit=limit,
        total_pages=total_pages,
    )


def list_paginated_post_comments(
    db: Session,
    post_id: int,
    current_user_id: int,
    page: int = 1,
    limit: int = 20,
) -> PaginatedCommunityCommentsResponse:
    """Lista comentários de uma publicação filtrando usuários bloqueados com paginação no banco."""
    blocked_ids = get_blocked_user_ids(db, current_user_id)
    q = db.query(CommunityPostComment).filter(CommunityPostComment.post_id == post_id)
    if blocked_ids:
        q = q.filter(~CommunityPostComment.user_id.in_(blocked_ids))

    total = q.count()
    total_pages = max(1, (total + limit - 1) // limit)
    comments = (
        q.options(joinedload(CommunityPostComment.user))
        .order_by(CommunityPostComment.created_at.asc(), CommunityPostComment.id.asc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )

    return PaginatedCommunityCommentsResponse(
        items=[format_comment(c) for c in comments],
        total=total,
        page=page,
        limit=limit,
        total_pages=total_pages,
    )
