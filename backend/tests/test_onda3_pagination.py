import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import inspect

from app.core.security import get_password_hash, create_access_token
from app.models.user import User
from app.models.community_feed import (
    CommunityPost,
    CommunityPostLike,
    CommunityPostComment,
    CommunityFollow,
    CommunityPostReport,
    CommunityStrike,
)
from app.models.community_stories import CommunityStory, CommunityStoryView
from app.services.startup_migrations import run_startup_auto_migrations
from tests.conftest import TestingSessionLocal, engine, client


def _headers_for(user_id: int) -> dict:
    token = create_access_token(data={"sub": str(user_id)})
    return {"Authorization": f"Bearer {token}"}


def test_community_likes_and_comments_pagination():
    db = TestingSessionLocal()
    try:
        suffix = uuid.uuid4().hex[:6]
        admin = User(
            name="Admin Comm O3",
            email=f"admin_o3_{suffix}@teste.com",
            hashed_password=get_password_hash("Pass123!"),
            role="admin",
            is_active=True,
        )
        db.add(admin)
        db.commit()
        db.refresh(admin)

        post = CommunityPost(user_id=admin.id, content=f"Post Onda 3 {suffix}")
        db.add(post)
        db.commit()
        db.refresh(post)

        base_dt = datetime(2026, 11, 1, 10, 0, 0, tzinfo=timezone.utc)
        for i in range(7):
            u = User(
                name=f"MembroO3 {i + 1} {suffix}",
                email=f"mem_o3_{i}_{suffix}@teste.com",
                hashed_password=get_password_hash("Pass123!"),
                role="aluno",
                is_active=True,
            )
            db.add(u)
            db.commit()
            db.refresh(u)

            db.add(CommunityPostLike(post_id=post.id, user_id=u.id, created_at=base_dt + timedelta(minutes=i)))
            db.add(
                CommunityPostComment(
                    post_id=post.id,
                    user_id=u.id,
                    content=f"Comentario O3 {i + 1}",
                    created_at=base_dt + timedelta(minutes=i),
                )
            )
        db.commit()

        headers = _headers_for(admin.id)

        # Likes paginados
        r_likes_1 = client.get(f"/api/v1/community/feed/{post.id}/likes?page=1&limit=5", headers=headers)
        assert r_likes_1.status_code == 200
        dl1 = r_likes_1.json()
        assert dl1["total"] == 7
        assert dl1["total_pages"] == 2
        assert len(dl1["items"]) == 5

        r_likes_2 = client.get(f"/api/v1/community/feed/{post.id}/likes?page=2&limit=5", headers=headers)
        assert r_likes_2.status_code == 200
        assert len(r_likes_2.json()["items"]) == 2
        assert client.get(f"/api/v1/community/feed/{post.id}/likes?limit=101", headers=headers).status_code == 422

        # Comentarios paginados
        r_comm_1 = client.get(f"/api/v1/community/feed/{post.id}/comments?page=1&limit=5", headers=headers)
        assert r_comm_1.status_code == 200
        dc1 = r_comm_1.json()
        assert dc1["total"] == 7
        assert dc1["total_pages"] == 2
        assert [c["content"] for c in dc1["items"]] == [
            "Comentario O3 1",
            "Comentario O3 2",
            "Comentario O3 3",
            "Comentario O3 4",
            "Comentario O3 5",
        ]

        r_comm_2 = client.get(f"/api/v1/community/feed/{post.id}/comments?page=2&limit=5", headers=headers)
        assert r_comm_2.status_code == 200
        assert [c["content"] for c in r_comm_2.json()["items"]] == [
            "Comentario O3 6",
            "Comentario O3 7",
        ]
        assert client.get(f"/api/v1/community/feed/{post.id}/comments?limit=101", headers=headers).status_code == 422
    finally:
        db.close()


def test_community_followers_and_following_pagination():
    db = TestingSessionLocal()
    try:
        suffix = uuid.uuid4().hex[:6]
        target = User(
            name="Alvo Follow O3",
            email=f"target_o3_{suffix}@teste.com",
            hashed_password=get_password_hash("Pass123!"),
            role="admin",
            is_active=True,
        )
        db.add(target)
        db.commit()
        db.refresh(target)

        base_dt = datetime(2026, 11, 2, 10, 0, 0, tzinfo=timezone.utc)
        for i in range(6):
            other = User(
                name=f"FollowUser {i + 1} {suffix}",
                email=f"fol_o3_{i}_{suffix}@teste.com",
                hashed_password=get_password_hash("Pass123!"),
                role="aluno",
                is_active=True,
            )
            db.add(other)
            db.commit()
            db.refresh(other)

            db.add(CommunityFollow(follower_id=other.id, following_id=target.id, created_at=base_dt + timedelta(minutes=i)))
            db.add(CommunityFollow(follower_id=target.id, following_id=other.id, created_at=base_dt + timedelta(minutes=i)))
        db.commit()

        headers = _headers_for(target.id)

        rf1 = client.get(f"/api/v1/community/feed/users/{target.id}/followers?page=1&limit=4", headers=headers)
        assert rf1.status_code == 200
        assert rf1.json()["total"] == 6
        assert rf1.json()["total_pages"] == 2
        assert len(rf1.json()["items"]) == 4

        rf2 = client.get(f"/api/v1/community/feed/users/{target.id}/followers?page=2&limit=4", headers=headers)
        assert rf2.status_code == 200
        assert len(rf2.json()["items"]) == 2

        rg1 = client.get(f"/api/v1/community/feed/users/{target.id}/following?page=1&limit=4", headers=headers)
        assert rg1.status_code == 200
        assert rg1.json()["total"] == 6
        assert len(rg1.json()["items"]) == 4

        rg2 = client.get(f"/api/v1/community/feed/users/{target.id}/following?page=2&limit=4", headers=headers)
        assert rg2.status_code == 200
        assert len(rg2.json()["items"]) == 2
        assert client.get(f"/api/v1/community/feed/users/{target.id}/followers?limit=101", headers=headers).status_code == 422
    finally:
        db.close()


def test_story_views_reports_and_appeals_pagination():
    db = TestingSessionLocal()
    try:
        suffix = uuid.uuid4().hex[:6]
        admin = User(
            name="Admin Mod O3",
            email=f"admin_mod_o3_{suffix}@teste.com",
            hashed_password=get_password_hash("Pass123!"),
            role="admin",
            is_active=True,
        )
        db.add(admin)
        db.commit()
        db.refresh(admin)

        now_naive = datetime.utcnow()
        story = CommunityStory(
            user_id=admin.id,
            media_url="/uploads/story_o3.jpg",
            media_type="image",
            expires_at=now_naive + timedelta(hours=24),
        )
        db.add(story)
        db.commit()
        db.refresh(story)

        post = CommunityPost(user_id=admin.id, content=f"Post denunciado {suffix}")
        db.add(post)
        db.commit()
        db.refresh(post)

        for i in range(6):
            u = User(
                name=f"ViewerMod {i + 1} {suffix}",
                email=f"vm_o3_{i}_{suffix}@teste.com",
                hashed_password=get_password_hash("Pass123!"),
                role="aluno",
                is_active=True,
            )
            db.add(u)
            db.commit()
            db.refresh(u)

            db.add(CommunityStoryView(story_id=story.id, user_id=u.id, viewed_at=now_naive + timedelta(minutes=i)))
            db.add(
                CommunityPostReport(
                    post_id=post.id,
                    reporter_id=u.id,
                    reason="spam",
                    status="pending",
                    created_at=datetime(2026, 11, 3, 10, 0, tzinfo=timezone.utc) + timedelta(minutes=i),
                )
            )
            db.add(
                CommunityStrike(
                    user_id=u.id,
                    moderator_id=admin.id,
                    reason=f"Strike {i + 1}",
                    strike_number=1,
                    appeal_status="pending",
                    appeal_reason="Justificativa",
                    created_at=datetime(2026, 11, 3, 11, 0, tzinfo=timezone.utc) + timedelta(minutes=i),
                )
            )
        db.commit()

        headers = _headers_for(admin.id)

        # Story views
        sv1 = client.get(f"/api/v1/community/stories/{story.id}/views?page=1&limit=4", headers=headers)
        assert sv1.status_code == 200
        assert sv1.json()["total"] == 6
        assert sv1.json()["total_pages"] == 2
        assert len(sv1.json()["items"]) == 4

        sv2 = client.get(f"/api/v1/community/stories/{story.id}/views?page=2&limit=4", headers=headers)
        assert sv2.status_code == 200
        assert len(sv2.json()["items"]) == 2

        # Admin reports
        rep1 = client.get("/api/v1/community/feed/admin/reports?status=pending&page=1&limit=4", headers=headers)
        assert rep1.status_code == 200
        drep1 = rep1.json()
        assert drep1["total"] >= 6
        assert len(drep1["items"]) == 4
        assert len(drep1["reports"]) == 4
        assert drep1["items"][0]["post_author_id"] is not None

        # Admin strike appeals
        app1 = client.get("/api/v1/community/admin/strikes/appeals?status_filter=pending&page=1&limit=4", headers=headers)
        assert app1.status_code == 200
        dapp1 = app1.json()
        assert dapp1["total"] >= 6
        assert len(dapp1["items"]) == 4

        assert client.get(f"/api/v1/community/stories/{story.id}/views?limit=101", headers=headers).status_code == 422
        assert client.get("/api/v1/community/feed/admin/reports?limit=101", headers=headers).status_code == 422
        assert client.get("/api/v1/community/admin/strikes/appeals?limit=101", headers=headers).status_code == 422
    finally:
        db.close()


def test_composite_indexes_created_by_auto_migration():
    run_startup_auto_migrations(engine)
    inspector = inspect(engine)

    expected_indexes = {
        "lesson_comments": "ix_lesson_comments_lesson_parent_created",
        "lesson_reports": "ix_lesson_reports_status_created",
        "lesson_notes": "ix_lesson_notes_lesson_user_created",
        "lesson_progress": "ix_lesson_progress_user_completed",
        "funnel_executions": "ix_funnel_executions_funnel_status_started",
        "community_posts": "ix_community_posts_feed_order",
        "community_post_likes": "ix_community_post_likes_post_created",
        "community_post_comments": "ix_community_post_comments_post_created",
        "community_post_views": "ix_community_post_views_post_created",
        "community_post_reports": "ix_community_post_reports_status_created",
        "community_follows": "ix_community_follows_following_created",
        "community_story_views": "ix_community_story_views_story_viewed",
        "community_strikes": "ix_community_strikes_appeal_created",
        "community_notifications": "ix_community_notifications_user_read_created",
        "support_topics": "ix_support_topics_status_created",
        "chat_messages": "ix_chat_messages_channel_course_id",
    }

    for table_name, index_name in expected_indexes.items():
        idx_names = {idx["name"] for idx in inspector.get_indexes(table_name)}
        assert index_name in idx_names, f"Índice {index_name} ausente na tabela {table_name}"

    follows_idx = {idx["name"] for idx in inspector.get_indexes("community_follows")}
    assert "ix_community_follows_follower_created" in follows_idx
