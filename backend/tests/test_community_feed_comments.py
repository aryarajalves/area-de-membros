"""Testes unitários de regressão para listagem do Feed da Comunidade com comentários."""
from fastapi.testclient import TestClient

from app.core.database import Base
from app.core.security import create_access_token, get_password_hash
from app.main import app
from app.models.community_feed import CommunityPost, CommunityPostComment
from app.models.user import User
from app.services.community_feed_service import format_post
from tests.conftest import TestingSessionLocal, engine

client = TestClient(app)


def test_community_feed_returns_200_with_post_comments():
    """Garante que GET /api/v1/community/feed não lance NameError ao formatar posts com comentários."""
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        user = db.query(User).filter(User.email == "feed_regression@example.com").first()
        if not user:
            user = User(
                email="feed_regression@example.com",
                name="Feed Tester",
                hashed_password=get_password_hash("SenhaForte123!"),
                role="superadmin",
                is_active=True,
                token_version=1,
            )
            db.add(user)
            db.commit()
            db.refresh(user)

        post = CommunityPost(user_id=user.id, content="Post de teste com comentário")
        db.add(post)
        db.flush()

        comment = CommunityPostComment(
            post_id=post.id,
            user_id=user.id,
            content="Comentário de teste",
        )
        db.add(comment)
        db.commit()
        db.refresh(post)

        # Valida chamada direta sem db (compatibilidade retroativa) e com db
        out_no_db = format_post(post, user.id)
        assert len(out_no_db.comments) == 1
        assert out_no_db.comments[0].content == "Comentário de teste"

        out_with_db = format_post(post, user.id, db=db)
        assert len(out_with_db.comments) == 1

        # Valida endpoint real GET /api/v1/community/feed?filter=all&page=1&limit=15
        token = create_access_token(data={"sub": str(user.id), "token_version": user.token_version})
        res = client.get(
            "/api/v1/community/feed?filter=all&page=1&limit=15",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert res.status_code == 200
        body = res.json()
        assert any(p["id"] == post.id and len(p["comments"]) == 1 for p in body["posts"])
    finally:
        db.close()
