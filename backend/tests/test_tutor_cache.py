from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient

from app.core.ai_security import clear_all_tutor_locks
from app.core.config import settings
from app.main import app
from app.models.course import Course, Lesson, Module, UserCourse
from app.models.tutor_ia import AiTutorMessage
from app.models.user import User
from app.services.tutor_cache_service import (
    get_cached_tutor_answer,
    invalidate_tutor_cache,
    normalize_tutor_question,
    set_cached_tutor_answer,
)
from tests.conftest import TestingSessionLocal

client = TestClient(app)


class FakeRedis:
    def __init__(self):
        self.store = {}

    def get(self, key):
        return self.store.get(key)

    def set(self, key, val, ex=None):
        self.store[key] = val

    def incr(self, key):
        cur = int(self.store.get(key, 0)) + 1
        self.store[key] = str(cur)
        return cur


def test_normalize_tutor_question_handles_accents_and_punctuation():
    q1 = "O que é um Mapa Astral?!"
    q2 = "  o que   e um mapa astral  "
    assert normalize_tutor_question(q1) == normalize_tutor_question(q2) == "o que e um mapa astral"


def test_tutor_cache_set_get_and_invalidate():
    fake = FakeRedis()
    with patch("app.services.tutor_cache_service.get_redis_client", return_value=fake):
        assert get_cached_tutor_answer(1, 10, "O que é mapa astral?") is None
        set_cached_tutor_answer(1, 10, "O que é mapa astral?", "Resposta cacheada.", [])
        hit = get_cached_tutor_answer(1, 10, "o que e mapa astral?!")
        assert hit is not None
        assert hit["reply"] == "Resposta cacheada."

        invalidate_tutor_cache()
        assert get_cached_tutor_answer(1, 10, "O que é mapa astral?") is None


def test_tutor_chat_uses_answer_cache_and_static_prompt_prefix():
    clear_all_tutor_locks()
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": settings.SUPERADMIN_EMAIL, "password": settings.SUPERADMIN_PASSWORD},
    )
    headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

    db = TestingSessionLocal()
    try:
        admin = db.query(User).filter(User.email == settings.SUPERADMIN_EMAIL).first()
        course = Course(title="Curso Cache Teste", description="Desc")
        db.add(course)
        db.commit()
        db.refresh(course)
        mod = Module(course_id=course.id, title="Módulo 1", order_index=1)
        db.add(mod)
        db.commit()
        db.refresh(mod)
        lesson = Lesson(module_id=mod.id, title="Aula Cache", order_index=1)
        db.add(lesson)
        db.commit()
        db.refresh(lesson)
        db.add(UserCourse(user_id=admin.id, course_id=course.id, access_duration="lifetime"))
        db.commit()
        course_id, lesson_id = course.id, lesson.id
    finally:
        db.close()

    fake_redis = FakeRedis()
    fake_resp = MagicMock()
    fake_resp.status_code = 200
    fake_resp.json.return_value = {
        "choices": [{"message": {"content": "Explicação do mapa astral."}}],
        "usage": {"prompt_tokens": 100, "completion_tokens": 20},
    }

    try:
        with patch("app.services.tutor_cache_service.get_redis_client", return_value=fake_redis):
            with patch("app.services.ai_rag_service.search_rag_chunks", new=AsyncMock(return_value=[])):
                with patch("app.services.ai_tutor_service.httpx.AsyncClient") as mock_client_cls:
                    mock_instance = AsyncMock()
                    mock_instance.post = AsyncMock(return_value=fake_resp)
                    mock_client_cls.return_value.__aenter__.return_value = mock_instance

                    # 1ª chamada: cache MISS -> chama OpenAI e valida prefixo estático sem nome do aluno
                    r1 = client.post(
                        "/api/v1/tutor-ia/chat",
                        json={"course_id": course_id, "lesson_id": lesson_id, "message": "O que é mapa astral?"},
                        headers=headers,
                    )
                    assert r1.status_code == 200
                    assert mock_instance.post.call_count == 1
                    sent_msgs = mock_instance.post.call_args.kwargs["json"]["messages"]
                    assert sent_msgs[0]["role"] == "system"
                    assert sent_msgs[1]["role"] == "system"
                    assert "Aluno atual:" in sent_msgs[1]["content"]

            # Limpa histórico para simular outro aluno clicando na mesma Dúvida Frequente
            db = TestingSessionLocal()
            try:
                db.query(AiTutorMessage).filter(AiTutorMessage.course_id == course_id).delete()
                db.commit()
            finally:
                db.close()

            with patch("app.services.ai_rag_service.search_rag_chunks", new=AsyncMock(return_value=[])):
                with patch("app.services.ai_tutor_service.httpx.AsyncClient") as mock_client_cls2:
                    r2 = client.post(
                        "/api/v1/tutor-ia/chat",
                        json={"course_id": course_id, "lesson_id": lesson_id, "message": "o que e mapa astral"},
                        headers=headers,
                    )
                    assert r2.status_code == 200
                    assert r2.json()["reply"] == "Explicação do mapa astral."
                    assert r2.json()["cost_brl"] == 0.0
                    mock_client_cls2.assert_not_called()
    finally:
        db = TestingSessionLocal()
        try:
            db.query(AiTutorMessage).filter(AiTutorMessage.course_id == course_id).delete()
            db.query(UserCourse).filter(UserCourse.course_id == course_id).delete()
            db.query(Lesson).filter(Lesson.id == lesson_id).delete()
            db.query(Module).filter(Module.course_id == course_id).delete()
            db.query(Course).filter(Course.id == course_id).delete()
            db.commit()
        finally:
            db.close()
