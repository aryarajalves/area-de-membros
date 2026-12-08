import json
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from app.core.database import Base
from app.core.security import create_access_token, get_password_hash
from app.main import app
from app.models.course import Course, Lesson, Module
from app.models.tutor_ia import AiKnowledgeChunk
from app.models.user import User
from tests.conftest import TestingSessionLocal, engine

client = TestClient(app)


@pytest.fixture
def qa_edit_setup():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        admin = db.query(User).filter(User.email == "admin_qa_edit@example.com").first()
        if not admin:
            admin = User(
                email="admin_qa_edit@example.com",
                name="Admin QA Edit",
                hashed_password=get_password_hash("Secret123!"),
                role="admin",
                is_active=True,
                token_version=1,
            )
            db.add(admin)

        student = db.query(User).filter(User.email == "student_qa_edit@example.com").first()
        if not student:
            student = User(
                email="student_qa_edit@example.com",
                name="Aluno QA Edit",
                hashed_password=get_password_hash("Secret123!"),
                role="user",
                is_active=True,
                token_version=1,
            )
            db.add(student)

        db.commit()
        db.refresh(admin)
        db.refresh(student)

        course = Course(title="Curso Astrologia QA", is_published=True)
        db.add(course)
        db.commit()
        db.refresh(course)

        mod = Module(title="Módulo Kiron", course_id=course.id, order_index=1)
        db.add(mod)
        db.commit()
        db.refresh(mod)

        lesson = Lesson(title="Kiron: O Curador Ferido", module_id=mod.id, order_index=1)
        db.add(lesson)
        db.commit()
        db.refresh(lesson)

        qa_chunk = AiKnowledgeChunk(
            course_id=course.id,
            module_id=mod.id,
            lesson_id=lesson.id,
            chunk_index=5,
            chunk_type="qa_pair",
            question_text="Qual é a origem do mito de Kiron?",
            answer_text="Kiron é filho de Saturno e de uma ninfa chamada Cronos.",
            content="Pergunta: Qual é a origem do mito de Kiron?\nResposta: Kiron é filho de Saturno e de uma ninfa chamada Cronos.",
            start_time_seconds=60,
            end_time_seconds=120,
            embedding_json=json.dumps([0.1, 0.2, 0.3]),
            token_count=20,
        )
        transcript_chunk = AiKnowledgeChunk(
            course_id=course.id,
            module_id=mod.id,
            lesson_id=lesson.id,
            chunk_index=0,
            chunk_type="transcript",
            content="Trecho normal de transcrição.",
            start_time_seconds=0,
            end_time_seconds=60,
            embedding_json=json.dumps([0.4, 0.5, 0.6]),
            token_count=5,
        )
        db.add(qa_chunk)
        db.add(transcript_chunk)
        db.commit()
        db.refresh(qa_chunk)
        db.refresh(transcript_chunk)

        admin_token = create_access_token({"sub": str(admin.id), "tv": admin.token_version})
        student_token = create_access_token({"sub": str(student.id), "tv": student.token_version})

        yield {
            "db": db,
            "qa_chunk_id": qa_chunk.id,
            "transcript_chunk_id": transcript_chunk.id,
            "admin_headers": {"Authorization": f"Bearer {admin_token}"},
            "student_headers": {"Authorization": f"Bearer {student_token}"},
        }
    finally:
        db.close()


def test_admin_can_edit_qa_chunk_and_reembed_vector(qa_edit_setup):
    fake_vector = [0.85, 0.15, 0.50]
    mock_embed = AsyncMock(return_value=[fake_vector])

    with patch("app.services.ai_rag_service.generate_embeddings_batch", mock_embed):
        res = client.put(
            f"/api/v1/tutor-ia/knowledge-base/chunks/{qa_edit_setup['qa_chunk_id']}/qa",
            headers=qa_edit_setup["admin_headers"],
            json={
                "question_text": "Quem são os pais mitológicos de Kiron?",
                "answer_text": "Kiron é filho do titã Cronos (Saturno) e da oceânide Filira.",
            },
        )

    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "success"
    assert body["chunk"]["question_text"] == "Quem são os pais mitológicos de Kiron?"
    assert body["chunk"]["answer_text"] == "Kiron é filho do titã Cronos (Saturno) e da oceânide Filira."

    mock_embed.assert_awaited_once()
    embedded_input = mock_embed.call_args[0][0][0]
    assert "Curso Astrologia QA" in embedded_input
    assert "Filira" in embedded_input

    db = TestingSessionLocal()
    try:
        updated = db.query(AiKnowledgeChunk).filter(AiKnowledgeChunk.id == qa_edit_setup["qa_chunk_id"]).first()
        assert updated.question_text == "Quem são os pais mitológicos de Kiron?"
        assert updated.answer_text == "Kiron é filho do titã Cronos (Saturno) e da oceânide Filira."
        assert json.loads(updated.embedding_json) == fake_vector
        assert "Filira" in updated.content
    finally:
        db.close()


def test_cannot_edit_non_qa_transcript_chunk(qa_edit_setup):
    res = client.put(
        f"/api/v1/tutor-ia/knowledge-base/chunks/{qa_edit_setup['transcript_chunk_id']}/qa",
        headers=qa_edit_setup["admin_headers"],
        json={
            "question_text": "Pergunta válida",
            "answer_text": "Resposta válida",
        },
    )
    assert res.status_code == 400
    assert "Q&A" in res.json()["detail"]


def test_edit_nonexistent_chunk_returns_404(qa_edit_setup):
    res = client.put(
        "/api/v1/tutor-ia/knowledge-base/chunks/999999/qa",
        headers=qa_edit_setup["admin_headers"],
        json={
            "question_text": "Pergunta válida",
            "answer_text": "Resposta válida",
        },
    )
    assert res.status_code == 404


def test_student_cannot_edit_qa_chunk(qa_edit_setup):
    res = client.put(
        f"/api/v1/tutor-ia/knowledge-base/chunks/{qa_edit_setup['qa_chunk_id']}/qa",
        headers=qa_edit_setup["student_headers"],
        json={
            "question_text": "Pergunta válida",
            "answer_text": "Resposta válida",
        },
    )
    assert res.status_code == 403
