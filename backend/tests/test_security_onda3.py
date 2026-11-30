import pytest
from unittest.mock import AsyncMock, patch
from pydantic import ValidationError

from app.core.security import create_access_token, get_password_hash
from app.models.course import Course, Lesson, LessonTranscription, Module, UserCourse
from app.models.user import User
from app.schemas.chat import ChatMessageCreate
from app.schemas.course import CommentCreate, LessonNoteCreate, LessonReportCreate
from app.schemas.introduction import IntroductionPostCreate, IntroductionPostUpdate
from app.schemas.support import SupportReplyCreate, SupportTopicCreate
from app.schemas.user import PublicRegisterRequest, RegisterWithInvite, UserProfileUpdate
from tests.conftest import TestingSessionLocal, client


def _get_or_create_user(db, email: str, role: str) -> User:
    u = db.query(User).filter(User.email == email).first()
    if not u:
        u = User(
            email=email,
            name=f"User {role}",
            hashed_password=get_password_hash("SenhaForte123!"),
            role=role,
            is_active=True,
            token_version=1,
        )
        db.add(u)
        db.commit()
        db.refresh(u)
    return u


def _auth_header(user: User) -> dict:
    token = create_access_token(data={"sub": str(user.id), "role": user.role, "token_version": user.token_version})
    return {"Authorization": f"Bearer {token}"}


def test_simulate_rag_search_typed_validation_and_success():
    db = TestingSessionLocal()
    try:
        admin = _get_or_create_user(db, "sec_onda3_admin@example.com", "admin")
        headers = _auth_header(admin)
    finally:
        db.close()

    # Query vazia -> 422
    assert client.post(
        "/api/v1/tutor-ia/knowledge-base/simulate-search",
        headers=headers,
        json={"query": ""},
    ).status_code == 422

    # Query acima de 1000 chars -> 422
    assert client.post(
        "/api/v1/tutor-ia/knowledge-base/simulate-search",
        headers=headers,
        json={"query": "a" * 1001},
    ).status_code == 422

    # course_id inválido (<= 0) -> 422
    assert client.post(
        "/api/v1/tutor-ia/knowledge-base/simulate-search",
        headers=headers,
        json={"query": "astrologia", "course_id": 0},
    ).status_code == 422

    # Busca válida
    with patch("app.services.ai_rag_service.search_rag_chunks", new=AsyncMock(return_value=[])):
        res_ok = client.post(
            "/api/v1/tutor-ia/knowledge-base/simulate-search",
            headers=headers,
            json={"query": "planetas"},
        )
    assert res_ok.status_code == 200
    assert res_ok.json() == {"query": "planetas", "results": []}


def test_schemas_enforce_max_length():
    with pytest.raises(ValidationError):
        CommentCreate(content="x" * 5001)

    with pytest.raises(ValidationError):
        LessonReportCreate(issue_type="video", description="x" * 5001)

    with pytest.raises(ValidationError):
        LessonNoteCreate(content="x" * 50001)

    with pytest.raises(ValidationError):
        SupportTopicCreate(course_id=1, title="Duvida", content="x" * 20001)

    with pytest.raises(ValidationError):
        SupportReplyCreate(content="x" * 20001)

    with pytest.raises(ValidationError):
        PublicRegisterRequest(name="x" * 151, email="a@b.com", password="SenhaForte123!")

    with pytest.raises(ValidationError):
        UserProfileUpdate(avatar_url="https://x.com/" + "a" * 2050)

    with pytest.raises(ValidationError):
        RegisterWithInvite(
            token="t" * 257,
            name="Nome",
            email="a@b.com",
            phone="11999999999",
            password="SenhaForte123!",
        )

    with pytest.raises(ValidationError):
        IntroductionPostCreate(title="Titulo", content="Conteudo longo", seeking="x" * 2001)

    with pytest.raises(ValidationError):
        IntroductionPostUpdate(website="https://" + "a" * 260)

    with pytest.raises(ValidationError):
        ChatMessageCreate(media_url="https://x.com/" + "a" * 2050)


def test_lesson_transcription_html_includes_sandbox_csp_headers():
    db = TestingSessionLocal()
    try:
        student = _get_or_create_user(db, "sec_onda3_student@example.com", "aluno")
        headers = _auth_header(student)

        course = Course(title="Curso HTML Sandbox", is_published=True)
        db.add(course)
        db.commit()
        db.refresh(course)

        mod = Module(course_id=course.id, title="Mod 1", order_index=1)
        db.add(mod)
        db.commit()
        db.refresh(mod)

        lesson = Lesson(module_id=mod.id, title="Aula HTML", order_index=1)
        db.add(lesson)
        db.commit()
        db.refresh(lesson)

        db.add(UserCourse(user_id=student.id, course_id=course.id))
        db.add(
            LessonTranscription(
                lesson_id=lesson.id,
                status="completed",
                summary_html="<!DOCTYPE html><html><body><h1>Resumo</h1></body></html>",
            )
        )
        db.commit()

        course_id = course.id
        mod_id = mod.id
        lesson_id = lesson.id
    finally:
        db.close()

    res = client.get(
        f"/api/v1/courses/{course_id}/modules/{mod_id}/lessons/{lesson_id}/transcription/html",
        headers=headers,
    )
    assert res.status_code == 200
    csp = res.headers.get("content-security-policy", "")
    assert "default-src 'none'" in csp
    assert "sandbox" in csp
    assert res.headers.get("x-content-type-options") == "nosniff"
    assert res.headers.get("referrer-policy") in ("no-referrer", "strict-origin-when-cross-origin")
