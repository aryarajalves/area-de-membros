import pytest
from datetime import datetime, timezone, timedelta
from app.core.config import settings
from app.core.security import get_password_hash
from app.models.user import User
from app.models.course import Course, UserCourse
from tests.conftest import TestingSessionLocal, client


def get_headers(email, password):
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def chat_members_seed():
    db = TestingSessionLocal()
    # 1. Admin
    admin = db.query(User).filter(User.email == "admin_chat_members@test.com").first()
    if not admin:
        admin = User(
            email="admin_chat_members@test.com",
            name="Admin Chat",
            hashed_password=get_password_hash("pass123"),
            role="admin",
            is_active=True,
            avatar_url="https://example.com/admin.jpg",
        )
        db.add(admin)
        db.commit()

    # 2. Aluno Matriculado
    student_enrolled = db.query(User).filter(User.email == "aluno_enrolled_chat@test.com").first()
    if not student_enrolled:
        student_enrolled = User(
            email="aluno_enrolled_chat@test.com",
            name="Aluno Matriculado",
            hashed_password=get_password_hash("pass123"),
            role="aluno",
            is_active=True,
            avatar_url="https://example.com/aluno1.jpg",
        )
        db.add(student_enrolled)
        db.commit()

    # 3. Aluno Sem Matrícula
    student_other = db.query(User).filter(User.email == "aluno_other_chat@test.com").first()
    if not student_other:
        student_other = User(
            email="aluno_other_chat@test.com",
            name="Aluno Outro Curso",
            hashed_password=get_password_hash("pass123"),
            role="aluno",
            is_active=True,
        )
        db.add(student_other)
        db.commit()

    # 4. Curso de Teste
    course = db.query(Course).filter(Course.title == "Curso Chat Membros Teste").first()
    if not course:
        course = Course(
            title="Curso Chat Membros Teste",
            description="Curso para validação de membros no chat",
            order_index=1,
            is_published=True,
        )
        db.add(course)
        db.commit()

    # 5. Matrícula ativa apenas para student_enrolled
    uc = db.query(UserCourse).filter(
        UserCourse.user_id == student_enrolled.id,
        UserCourse.course_id == course.id,
    ).first()
    if not uc:
        uc = UserCourse(
            user_id=student_enrolled.id,
            course_id=course.id,
            access_duration="lifetime",
            expires_at=None,
        )
        db.add(uc)
        db.commit()

    data = {
        "admin_id": admin.id,
        "student_enrolled_id": student_enrolled.id,
        "student_other_id": student_other.id,
        "course_id": course.id,
    }
    db.close()
    return data


def test_list_general_chat_members(chat_members_seed):
    """Valida que o canal geral retorna todos os alunos, admins e o superadmin."""
    headers = get_headers(settings.SUPERADMIN_EMAIL, settings.SUPERADMIN_PASSWORD)
    res = client.get("/api/v1/chat/members?channel_type=general", headers=headers)
    assert res.status_code == 200, res.text
    data = res.json()

    assert data["channel_type"] == "general"
    assert data["channel_name"] == "Comunidade Geral"
    assert data["total_members"] >= 3

    # Superadmin presente
    superadmin_emails = [u["email"] for u in data["superadmins"]]
    assert settings.SUPERADMIN_EMAIL in superadmin_emails

    # Admin presente
    admin_emails = [u["email"] for u in data["admins"]]
    assert "admin_chat_members@test.com" in admin_emails

    # Ambos os alunos presentes no canal geral
    student_emails = [u["email"] for u in data["students"]]
    assert "aluno_enrolled_chat@test.com" in student_emails
    assert "aluno_other_chat@test.com" in student_emails

    # Valida estrutura do membro
    first_member = data["superadmins"][0]
    assert "id" in first_member
    assert "name" in first_member
    assert "role" in first_member
    assert "avatar_url" in first_member
    assert "is_online" in first_member


def test_list_course_chat_members_filtering(chat_members_seed):
    """Valida que o canal de curso filtra apenas alunos matriculados, mantendo admins."""
    headers = get_headers(settings.SUPERADMIN_EMAIL, settings.SUPERADMIN_PASSWORD)
    cid = chat_members_seed["course_id"]
    res = client.get(f"/api/v1/chat/members?channel_type=course&course_id={cid}", headers=headers)
    assert res.status_code == 200, res.text
    data = res.json()

    assert data["channel_type"] == "course"
    assert data["course_id"] == cid
    assert "Curso Chat Membros Teste" in data["channel_name"]

    # Aluno matriculado DEVE estar na lista
    student_emails = [u["email"] for u in data["students"]]
    assert "aluno_enrolled_chat@test.com" in student_emails

    # Aluno não matriculado NÃO deve estar na lista do curso
    assert "aluno_other_chat@test.com" not in student_emails

    # Superadmin e admin continuam com acesso ao canal do curso
    superadmin_emails = [u["email"] for u in data["superadmins"]]
    assert settings.SUPERADMIN_EMAIL in superadmin_emails
    admin_emails = [u["email"] for u in data["admins"]]
    assert "admin_chat_members@test.com" in admin_emails


def test_list_chat_members_unauthorized():
    """Valida que acesso sem token JWT é bloqueado com 401 Unauthorized."""
    res = client.get("/api/v1/chat/members")
    assert res.status_code == 401


def test_list_chat_members_students_pagination_ordering_and_search(chat_members_seed):
    """Valida paginação de 20 alunos por página, ordenação (online primeiro + A-Z) e busca."""
    from unittest.mock import patch

    db = TestingSessionLocal()
    created_emails = []
    online_user_id = None
    try:
        for i in range(1, 26):
            email = f"pag_aluno_{i:02d}@test.com"
            created_emails.append(email)
            existing = db.query(User).filter(User.email == email).first()
            if not existing:
                u = User(
                    email=email,
                    name=f"Pag Aluno {i:02d}",
                    hashed_password=get_password_hash("pass123"),
                    role="aluno",
                    is_active=True,
                )
                db.add(u)
                db.commit()
                db.refresh(u)
                if i == 25:
                    online_user_id = u.id
            else:
                if i == 25:
                    online_user_id = existing.id
    finally:
        db.close()

    headers = get_headers(settings.SUPERADMIN_EMAIL, settings.SUPERADMIN_PASSWORD)

    with patch("app.services.chat_ws_manager.chat_manager.get_online_user_ids", return_value={online_user_id}):
        # Página 1 com limite 20
        res_p1 = client.get("/api/v1/chat/members?channel_type=general&students_page=1&students_limit=20", headers=headers)
        assert res_p1.status_code == 200, res_p1.text
        p1 = res_p1.json()
        assert len(p1["students"]) == 20
        assert p1["students_page"] == 1
        assert p1["students_limit"] == 20
        assert p1["students_total"] >= 27
        assert p1["students_total_pages"] >= 2
        assert p1["students_has_next"] is True
        assert p1["students_has_prev"] is False
        # O aluno online (Pag Aluno 25) deve vir antes dos offline na página 1
        assert p1["students"][0]["id"] == online_user_id
        assert p1["students"][0]["is_online"] is True

        # Página 2
        res_p2 = client.get("/api/v1/chat/members?channel_type=general&students_page=2&students_limit=20", headers=headers)
        assert res_p2.status_code == 200, res_p2.text
        p2 = res_p2.json()
        assert p2["students_page"] == 2
        assert p2["students_has_prev"] is True
        assert len(p2["students"]) >= 7

        # Busca por 'Pag Aluno 25' em toda a base
        res_search = client.get("/api/v1/chat/members?channel_type=general&search=Pag%20Aluno%2025", headers=headers)
        assert res_search.status_code == 200, res_search.text
        sdata = res_search.json()
        assert sdata["students_total"] == 1
        assert len(sdata["students"]) == 1
        assert sdata["students"][0]["email"] == "pag_aluno_25@test.com"
