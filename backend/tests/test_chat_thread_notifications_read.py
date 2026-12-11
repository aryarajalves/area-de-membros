"""Testes unitários para marcação individual de leitura em notificações de thread no chat."""
from fastapi.testclient import TestClient

from app.core.database import Base
from app.core.security import create_access_token, get_password_hash
from app.main import app
from app.models.chat import ChatMessage
from app.models.user import User
from tests.conftest import TestingSessionLocal, engine

client = TestClient(app)


def _auth(user_id: int) -> dict:
    token = create_access_token(data={"sub": str(user_id), "token_version": 1})
    return {"Authorization": f"Bearer {token}"}


def test_mark_thread_reply_notification_as_read():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        owner = User(
            email="thread_owner@example.com",
            name="Dono da Thread",
            hashed_password=get_password_hash("SenhaForte123!"),
            role="admin",
            is_active=True,
            token_version=1,
        )
        replier = User(
            email="thread_replier@example.com",
            name="Regina Aluna",
            hashed_password=get_password_hash("SenhaForte123!"),
            role="aluno",
            is_active=True,
            token_version=1,
        )
        db.add_all([owner, replier])
        db.flush()

        parent_msg = ChatMessage(
            user_id=owner.id,
            channel_type="general",
            message="Mensagem inicial",
        )
        db.add(parent_msg)
        db.flush()

        reply_msg = ChatMessage(
            user_id=replier.id,
            parent_id=parent_msg.id,
            channel_type="general",
            message="Obrigada!",
            is_read=False,
        )
        db.add(reply_msg)
        db.commit()

        # Antes de marcar como lida, aparece na inbox
        res_inbox_before = client.get("/api/v1/chat/notifications?tab=inbox", headers=_auth(owner.id))
        assert res_inbox_before.status_code == 200
        assert any(n["id"] == reply_msg.id and n["type"] == "thread_reply" for n in res_inbox_before.json())

        # Outro usuário não pode marcar notificação que não é da sua thread
        res_forbidden = client.patch(f"/api/v1/chat/threads/{reply_msg.id}/read", headers=_auth(replier.id))
        assert res_forbidden.status_code == 404

        # Dono marca como lida -> sai da inbox
        res_mark = client.patch(f"/api/v1/chat/threads/{reply_msg.id}/read", headers=_auth(owner.id))
        assert res_mark.status_code == 200
        assert res_mark.json()["ok"] is True

        res_inbox_after = client.get("/api/v1/chat/notifications?tab=inbox", headers=_auth(owner.id))
        assert res_inbox_after.status_code == 200
        assert not any(n["id"] == reply_msg.id and n["type"] == "thread_reply" for n in res_inbox_after.json())
    finally:
        db.close()
