import pytest
from sqlalchemy import inspect

from app.core.security import get_password_hash
from app.models.chat import ChatMessage
from app.models.user import User
from app.services.startup_migrations import run_startup_auto_migrations
from tests.conftest import TestingSessionLocal, client, engine


def _login_headers(email: str, password: str) -> dict:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def _ensure_user(db, email: str, name: str, role: str, password: str) -> User:
    user = db.query(User).filter(User.email == email).first()
    if not user:
        user = User(
            email=email,
            name=name,
            role=role,
            hashed_password=get_password_hash(password),
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    return user


@pytest.fixture
def chat_edit_env():
    db = TestingSessionLocal()
    try:
        author = _ensure_user(db, "autor_chat_edit@test.com", "Autor Edit", "aluno", "AutorEdit123!")
        other = _ensure_user(db, "outro_chat_edit@test.com", "Outro User", "aluno", "OutroEdit123!")
        admin = _ensure_user(db, "admin_chat_edit@test.com", "Admin Edit", "admin", "AdminEdit123!")

        yield {
            "db": db,
            "author": author,
            "other": other,
            "admin": admin,
            "author_headers": _login_headers("autor_chat_edit@test.com", "AutorEdit123!"),
            "other_headers": _login_headers("outro_chat_edit@test.com", "OutroEdit123!"),
            "admin_headers": _login_headers("admin_chat_edit@test.com", "AdminEdit123!"),
        }
    finally:
        db.close()


def test_startup_migration_adds_chat_edited_at_idempotently():
    """Garante que a coluna edited_at existe em chat_messages após auto-migração idempotente."""
    run_startup_auto_migrations(engine)
    run_startup_auto_migrations(engine)
    cols = {c["name"] for c in inspect(engine).get_columns("chat_messages")}
    assert "edited_at" in cols


def test_author_can_edit_own_message_and_marks_as_edited(chat_edit_env):
    """Autor consegue editar sua própria mensagem e recebe is_edited=True e edited_at preenchido."""
    env = chat_edit_env

    send_res = client.post(
        "/api/v1/chat/messages",
        json={"channel_type": "general", "message": "Mensagem original com erro de digitação"},
        headers=env["author_headers"],
    )
    assert send_res.status_code == 201, send_res.text
    msg_id = send_res.json()["id"]
    assert send_res.json()["is_edited"] is False
    assert send_res.json()["can_edit"] is True

    edit_res = client.patch(
        f"/api/v1/chat/messages/{msg_id}",
        json={"message": "Mensagem corrigida com sucesso!"},
        headers=env["author_headers"],
    )
    assert edit_res.status_code == 200, edit_res.text
    data = edit_res.json()
    assert data["message"] == "Mensagem corrigida com sucesso!"
    assert data["is_edited"] is True
    assert data["edited_at"] is not None
    assert data["can_edit"] is True

    # Verifica persistência na listagem
    list_res = client.get("/api/v1/chat/messages?channel_type=general", headers=env["author_headers"])
    assert list_res.status_code == 200
    found = next((m for m in list_res.json() if m["id"] == msg_id), None)
    assert found is not None
    assert found["message"] == "Mensagem corrigida com sucesso!"
    assert found["is_edited"] is True


def test_other_user_and_admin_cannot_edit_someone_elses_message(chat_edit_env):
    """Outro aluno ou admin NÃO pode editar mensagem de outro autor (HTTP 403)."""
    env = chat_edit_env

    send_res = client.post(
        "/api/v1/chat/messages",
        json={"channel_type": "general", "message": "Texto do autor"},
        headers=env["author_headers"],
    )
    assert send_res.status_code == 201
    msg_id = send_res.json()["id"]

    # Outro aluno tenta editar -> 403
    res_other = client.patch(
        f"/api/v1/chat/messages/{msg_id}",
        json={"message": "Tentativa de invasão"},
        headers=env["other_headers"],
    )
    assert res_other.status_code == 403

    # Admin tenta editar mensagem de terceiro -> 403 (integridade do autor)
    res_admin = client.patch(
        f"/api/v1/chat/messages/{msg_id}",
        json={"message": "Tentativa de edição por admin"},
        headers=env["admin_headers"],
    )
    assert res_admin.status_code == 403


def test_cannot_edit_empty_or_deleted_message(chat_edit_env):
    """Rejeita texto só com espaços (400) e rejeita edição de mensagem já apagada (400)."""
    env = chat_edit_env

    send_res = client.post(
        "/api/v1/chat/messages",
        json={"channel_type": "general", "message": "Mensagem para testar limites"},
        headers=env["author_headers"],
    )
    msg_id = send_res.json()["id"]

    # Só espaços -> 400
    empty_res = client.patch(
        f"/api/v1/chat/messages/{msg_id}",
        json={"message": "     "},
        headers=env["author_headers"],
    )
    assert empty_res.status_code == 400

    # Autor apaga a mensagem (soft delete) -> não pode mais editar (400)
    del_res = client.delete(f"/api/v1/chat/messages/{msg_id}", headers=env["author_headers"])
    assert del_res.status_code == 200

    edit_deleted = client.patch(
        f"/api/v1/chat/messages/{msg_id}",
        json={"message": "Tentando editar apagada"},
        headers=env["author_headers"],
    )
    assert edit_deleted.status_code == 400
