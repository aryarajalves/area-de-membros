"""Testes de integração para marcar e desmarcar feedback (like/dislike) do Tutor IA."""

import uuid
from fastapi.testclient import TestClient

from app.core.database import Base
from app.core.security import create_access_token, get_password_hash
from app.main import app
from app.models.course import Course
from app.models.tutor_ia import AiTutorMessage
from app.models.user import User
from tests.conftest import TestingSessionLocal, engine

client = TestClient(app)


def _auth(user_id: int) -> dict:
    token = create_access_token(data={"sub": str(user_id), "token_version": 1})
    return {"Authorization": f"Bearer {token}"}


def test_submit_and_toggle_off_like_and_dislike_feedback():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        aluno = User(
            email=f"fb_{uuid.uuid4().hex[:8]}@example.com",
            name="Aluno Feedback",
            hashed_password=get_password_hash("SenhaForte123!"),
            role="aluno",
            is_active=True,
            token_version=1,
        )
        db.add(aluno)
        db.flush()

        course = Course(title="Curso Feedback Toggle", is_published=True)
        db.add(course)
        db.flush()

        msg = AiTutorMessage(
            user_id=aluno.id,
            course_id=course.id,
            role="assistant",
            content="Resposta teste do tutor",
        )
        db.add(msg)
        db.commit()

        # 1. Marca como like
        res_like = client.post(
            f"/api/v1/tutor-ia/messages/{msg.id}/feedback",
            headers=_auth(aluno.id),
            json={"rating": "like"},
        )
        assert res_like.status_code == 200
        assert res_like.json()["rating"] == "like"

        # 2. Desmarca like (rating=None)
        res_unlike = client.post(
            f"/api/v1/tutor-ia/messages/{msg.id}/feedback",
            headers=_auth(aluno.id),
            json={"rating": None},
        )
        assert res_unlike.status_code == 200
        assert res_unlike.json()["status"] == "removed"
        assert res_unlike.json()["rating"] is None

        # 3. Marca como dislike com justificativa e depois desmarca
        res_dislike = client.post(
            f"/api/v1/tutor-ia/messages/{msg.id}/feedback",
            headers=_auth(aluno.id),
            json={"rating": "dislike", "feedback_text": "Faltou exemplo"},
        )
        assert res_dislike.status_code == 200
        assert res_dislike.json()["rating"] == "dislike"

        res_undislike = client.post(
            f"/api/v1/tutor-ia/messages/{msg.id}/feedback",
            headers=_auth(aluno.id),
            json={"rating": None},
        )
        assert res_undislike.status_code == 200
        assert res_undislike.json()["rating"] is None
        assert res_undislike.json()["feedback_text"] is None

        db.refresh(msg)
        assert msg.feedback_rating is None
        assert msg.feedback_text is None
        assert msg.feedback_at is None
    finally:
        db.close()
