"""Testes unitários para gestão centralizada de comentários e listagem de curtidas."""
from fastapi.testclient import TestClient

from app.core.database import Base
from app.core.security import create_access_token, get_password_hash
from app.main import app
from app.models.course import Course, Lesson, LessonComment, LessonCommentLike, Module
from app.models.user import User
from tests.conftest import TestingSessionLocal, engine

client = TestClient(app)


def _auth(user_id: int) -> dict:
    token = create_access_token(data={"sub": str(user_id), "token_version": 1})
    return {"Authorization": f"Bearer {token}"}


def test_manage_course_comments_and_likes_listing():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        admin = User(
            email="cm_admin@example.com",
            name="Admin Coment",
            hashed_password=get_password_hash("SenhaForte123!"),
            role="admin",
            is_active=True,
            token_version=1,
        )
        aluno = User(
            email="cm_aluno@example.com",
            name="Mireille Aluna",
            hashed_password=get_password_hash("SenhaForte123!"),
            role="aluno",
            is_active=True,
            token_version=1,
        )
        db.add_all([admin, aluno])
        db.flush()

        course = Course(title="AstroWake", is_published=True)
        db.add(course)
        db.flush()
        mod = Module(course_id=course.id, title="Módulo 1", order_index=0)
        db.add(mod)
        db.flush()
        lesson = Lesson(module_id=mod.id, title="Saturno", content_type="video", order_index=0)
        db.add(lesson)
        db.flush()

        c_unanswered = LessonComment(lesson_id=lesson.id, user_id=aluno.id, content="Dúvida pendente")
        c_answered = LessonComment(lesson_id=lesson.id, user_id=aluno.id, content="Comentário respondido")
        db.add_all([c_unanswered, c_answered])
        db.flush()

        db.add(LessonComment(lesson_id=lesson.id, user_id=admin.id, parent_id=c_answered.id, content="Respondido!"))
        db.add(LessonCommentLike(comment_id=c_unanswered.id, user_id=aluno.id))
        db.commit()

        # Aluno não acessa
        assert client.get("/api/v1/courses/comments/manage", headers=_auth(aluno.id)).status_code == 403
        assert client.get(f"/api/v1/courses/comments/{c_unanswered.id}/likes", headers=_auth(aluno.id)).status_code == 403

        # Admin filtra sem resposta
        res_unanswered = client.get(
            f"/api/v1/courses/comments/manage?course_id={course.id}&status=unanswered",
            headers=_auth(admin.id),
        )
        assert res_unanswered.status_code == 200
        data = res_unanswered.json()
        assert data["total"] == 1
        assert data["items"][0]["content"] == "Dúvida pendente"
        assert data["items"][0]["likes_count"] == 1

        # Admin lista quem curtiu
        res_likes = client.get(
            f"/api/v1/courses/comments/{c_unanswered.id}/likes",
            headers=_auth(admin.id),
        )
        assert res_likes.status_code == 200
        likes_data = res_likes.json()
        assert likes_data["total"] == 1
        assert likes_data["items"][0]["user_name"] == "Mireille Aluna"
        assert likes_data["items"][0]["user_email"] == "cm_aluno@example.com"

        # Marca comentário como lido manualmente e verifica filtro unread/read
        res_mark_read = client.patch(
            f"/api/v1/courses/comments/{c_unanswered.id}/read",
            json={"is_read": True},
            headers=_auth(admin.id),
        )
        assert res_mark_read.status_code == 200
        assert res_mark_read.json()["is_read_by_admin"] is True

        res_read = client.get(
            f"/api/v1/courses/comments/manage?course_id={course.id}&status=read",
            headers=_auth(admin.id),
        )
        assert res_read.status_code == 200
        assert res_read.json()["total"] == 1
        assert res_read.json()["items"][0]["id"] == c_unanswered.id
        assert res_read.json()["items"][0]["is_read_by_admin"] is True

        res_unread = client.get(
            f"/api/v1/courses/comments/manage?course_id={course.id}&status=unread",
            headers=_auth(admin.id),
        )
        assert res_unread.status_code == 200
        assert res_unread.json()["total"] == 1
        assert res_unread.json()["items"][0]["id"] == c_answered.id

        # Quando admin responde a um comentário não lido, ele é marcado como lido automaticamente
        res_reply = client.post(
            f"/api/v1/courses/{course.id}/modules/{mod.id}/lessons/{lesson.id}/comments",
            json={"content": "Resposta oficial", "parent_id": c_answered.id},
            headers=_auth(admin.id),
        )
        assert res_reply.status_code == 201
        db.expire_all()
        refreshed = db.query(LessonComment).filter(LessonComment.id == c_answered.id).first()
        assert refreshed.is_read_by_admin is True
    finally:
        db.close()
