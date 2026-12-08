from fastapi.testclient import TestClient

from app.core.database import Base
from app.core.security import create_access_token, get_password_hash
from app.main import app
from app.models.community_feed import CommunityPost, CommunityPostComment
from app.models.user import User
from tests.conftest import TestingSessionLocal, engine

client = TestClient(app)


def test_comment_reaction_and_thread_reply():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        user = db.query(User).filter(User.email == "feed_thread_test_admin@example.com").first()
        if not user:
            user = User(
                email="feed_thread_test_admin@example.com",
                name="Admin Thread",
                hashed_password=get_password_hash("Secret123!"),
                role="admin",
                is_active=True,
                token_version=1,
            )
            db.add(user)
            db.commit()
            db.refresh(user)

        post = CommunityPost(
            user_id=user.id,
            content="Post para testar thread e reação em comentário",
            category="geral",
        )
        db.add(post)
        db.commit()
        db.refresh(post)

        parent_comment = CommunityPostComment(
            post_id=post.id,
            user_id=user.id,
            content="Comentário pai",
            media_type="text",
        )
        db.add(parent_comment)
        db.commit()
        db.refresh(parent_comment)

        token = create_access_token({"sub": str(user.id), "tv": user.token_version})
        headers = {"Authorization": f"Bearer {token}"}
        post_id = post.id
        parent_id = parent_comment.id
    finally:
        db.close()

    # 1. Reagir ao comentário (adicionar ❤️)
    res_react = client.post(
        f"/api/v1/community/feed/comments/{parent_id}/react",
        headers=headers,
        json={"emoji": "❤️"},
    )
    assert res_react.status_code == 200
    data_react = res_react.json()
    assert data_react["active"] is True
    assert data_react["reactions"][0]["emoji"] == "❤️"
    assert data_react["reactions"][0]["count"] == 1
    assert data_react["reactions"][0]["user_reacted"] is True

    # 2. Remover reação (toggle)
    res_unreact = client.post(
        f"/api/v1/community/feed/comments/{parent_id}/react",
        headers=headers,
        json={"emoji": "❤️"},
    )
    assert res_unreact.status_code == 200
    assert res_unreact.json()["active"] is False
    assert res_unreact.json()["reactions"] == []

    # 3. Criar resposta (thread de 1 nível)
    res_reply = client.post(
        f"/api/v1/community/feed/{post_id}/comments",
        headers=headers,
        json={"content": "Resposta na thread!", "parent_id": parent_id},
    )
    assert res_reply.status_code == 201
    reply_data = res_reply.json()
    assert reply_data["parent_id"] == parent_id

    # 4. Responder à resposta também agrupa no comentário pai raiz (1 nível)
    res_nested = client.post(
        f"/api/v1/community/feed/{post_id}/comments",
        headers=headers,
        json={"content": "Segunda resposta na mesma thread!", "parent_id": reply_data["id"]},
    )
    assert res_nested.status_code == 201
    assert res_nested.json()["parent_id"] == parent_id
