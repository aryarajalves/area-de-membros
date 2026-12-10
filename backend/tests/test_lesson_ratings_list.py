"""Testes unitários para listagem de quem avaliou a aula (Admin/Superadmin)."""
from fastapi.testclient import TestClient

from app.core.database import Base
from app.core.security import create_access_token, get_password_hash
from app.main import app
from app.models.course import Course, Lesson, LessonRating, Module
from app.models.user import User
from tests.conftest import TestingSessionLocal, engine

client = TestClient(app)


def _auth(user_id: int) -> dict:
    token = create_access_token(data={"sub": str(user_id), "token_version": 1})
    return {"Authorization": f"Bearer {token}"}


def test_list_lesson_ratings_detail_requires_manager_and_returns_users():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        admin = User(
            email="rating_admin@example.com",
            name="Admin Aval",
            hashed_password=get_password_hash("SenhaForte123!"),
            role="admin",
            is_active=True,
            token_version=1,
        )
        aluno = User(
            email="rating_aluno@example.com",
            name="Maria Avaliadora",
            hashed_password=get_password_hash("SenhaForte123!"),
            role="aluno",
            is_active=True,
            token_version=1,
        )
        db.add_all([admin, aluno])
        db.flush()

        course = Course(title="Curso Aval", is_published=True)
        db.add(course)
        db.flush()
        mod = Module(course_id=course.id, title="Mod 1", order_index=0)
        db.add(mod)
        db.flush()
        lesson = Lesson(module_id=mod.id, title="Aula Aval", content_type="video", order_index=0)
        db.add(lesson)
        db.flush()

        db.add(LessonRating(lesson_id=lesson.id, user_id=aluno.id, rating=5))
        db.commit()

        # Aluno não pode listar
        res_forbidden = client.get(
            f"/api/v1/courses/{course.id}/lessons/{lesson.id}/ratings",
            headers=_auth(aluno.id),
        )
        assert res_forbidden.status_code == 403

        # Admin lista com paginação
        res_ok = client.get(
            f"/api/v1/courses/{course.id}/lessons/{lesson.id}/ratings?page=1&limit=10",
            headers=_auth(admin.id),
        )
        assert res_ok.status_code == 200
        data = res_ok.json()
        assert data["total"] == 1
        assert data["items"][0]["user_name"] == "Maria Avaliadora"
        assert data["items"][0]["user_email"] == "rating_aluno@example.com"
        assert data["items"][0]["rating"] == 5
    finally:
        db.close()
