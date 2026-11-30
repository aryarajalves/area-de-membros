import pytest
from app.core.config import settings
from app.core.security import get_password_hash
from app.models.user import User
from app.models.chat import ChatMessage, ChatMessageLike
from app.models.course import Course, UserCourse
from tests.conftest import TestingSessionLocal, client


def get_headers(email, password):
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def message_likes_seed():
    db = TestingSessionLocal()
    try:
        # Superadmin para autenticar e autor
        author = db.query(User).filter(User.email == settings.SUPERADMIN_EMAIL).first()

        # Mensagem no canal geral com 15 curtidas
        msg = ChatMessage(
            channel_type="general",
            user_id=author.id,
            message="Publicação com muitas reações para paginação",
        )
        db.add(msg)
        db.commit()
        db.refresh(msg)

        for i in range(1, 16):
            email = f"liker_{i:02d}@test.com"
            u = db.query(User).filter(User.email == email).first()
            if not u:
                u = User(
                    email=email,
                    name=f"Curtidor {i:02d}",
                    hashed_password=get_password_hash("pass123"),
                    role="aluno",
                    is_active=True,
                )
                db.add(u)
                db.commit()
                db.refresh(u)
            like = ChatMessageLike(message_id=msg.id, user_id=u.id)
            db.add(like)
        db.commit()

        # Curso exclusivo e mensagem do curso para teste anti-IDOR
        course = Course(
            title="Curso Restrito Likes",
            description="Teste IDOR",
            order_index=99,
            is_published=True,
        )
        db.add(course)
        db.commit()
        db.refresh(course)

        course_msg = ChatMessage(
            channel_type="course",
            course_id=course.id,
            user_id=author.id,
            message="Mensagem exclusiva do curso",
        )
        db.add(course_msg)
        db.commit()
        db.refresh(course_msg)

        outsider = db.query(User).filter(User.email == "outsider_likes@test.com").first()
        if not outsider:
            outsider = User(
                email="outsider_likes@test.com",
                name="Aluno Sem Acesso",
                hashed_password=get_password_hash("pass123"),
                role="aluno",
                is_active=True,
            )
            db.add(outsider)
            db.commit()

        return {
            "general_msg_id": msg.id,
            "course_msg_id": course_msg.id,
        }
    finally:
        db.close()


def test_list_message_likes_pagination_max_10(message_likes_seed):
    """Valida que a listagem de curtidas pagina em no máximo 10 usuários por página."""
    headers = get_headers(settings.SUPERADMIN_EMAIL, settings.SUPERADMIN_PASSWORD)
    msg_id = message_likes_seed["general_msg_id"]

    # Página 1
    res_p1 = client.get(f"/api/v1/chat/messages/{msg_id}/likes?page=1&limit=10", headers=headers)
    assert res_p1.status_code == 200, res_p1.text
    p1 = res_p1.json()
    assert p1["message_id"] == msg_id
    assert p1["total_likes"] == 15
    assert p1["page"] == 1
    assert p1["limit"] == 10
    assert p1["total_pages"] == 2
    assert p1["has_next"] is True
    assert p1["has_prev"] is False
    assert len(p1["users"]) == 10

    # Página 2
    res_p2 = client.get(f"/api/v1/chat/messages/{msg_id}/likes?page=2&limit=10", headers=headers)
    assert res_p2.status_code == 200, res_p2.text
    p2 = res_p2.json()
    assert p2["page"] == 2
    assert p2["has_next"] is False
    assert p2["has_prev"] is True
    assert len(p2["users"]) == 5

    # Não há duplicidade entre página 1 e página 2
    p1_ids = {u["id"] for u in p1["users"]}
    p2_ids = {u["id"] for u in p2["users"]}
    assert p1_ids.isdisjoint(p2_ids)


def test_list_message_likes_rejects_limit_above_10(message_likes_seed):
    """Valida que limit > 10 é rejeitado com 422."""
    headers = get_headers(settings.SUPERADMIN_EMAIL, settings.SUPERADMIN_PASSWORD)
    msg_id = message_likes_seed["general_msg_id"]
    res = client.get(f"/api/v1/chat/messages/{msg_id}/likes?page=1&limit=25", headers=headers)
    assert res.status_code == 422


def test_list_message_likes_not_found_and_idor(message_likes_seed):
    """Valida 404 para mensagem inexistente e 403 para aluno não matriculado no canal de curso."""
    super_headers = get_headers(settings.SUPERADMIN_EMAIL, settings.SUPERADMIN_PASSWORD)
    res_404 = client.get("/api/v1/chat/messages/9999999/likes", headers=super_headers)
    assert res_404.status_code == 404

    outsider_headers = get_headers("outsider_likes@test.com", "pass123")
    res_403 = client.get(
        f"/api/v1/chat/messages/{message_likes_seed['course_msg_id']}/likes",
        headers=outsider_headers,
    )
    assert res_403.status_code == 403
