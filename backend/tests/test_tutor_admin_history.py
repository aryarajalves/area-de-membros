"""
Testes unitários dos endpoints paginados de Histórico do Tutor IA por etapas:
Alunos -> Aulas do Aluno -> Mensagens da Aula em ordem cronológica.
"""
import secrets
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.core.database import SessionLocal
from app.core.security import create_access_token, get_password_hash
from app.main import app
from app.models.course import Course, Lesson, Module
from app.models.tutor_ia import AiTutorMessage
from app.models.user import User

client = TestClient(app)


@pytest.fixture
def history_env():
    db = SessionLocal()
    suffix = secrets.token_hex(4)
    created_user_ids = []
    created_course_ids = []

    admin = User(
        email=f"th_admin_{suffix}@test.com",
        name="Admin Histórico",
        role="superadmin",
        hashed_password=get_password_hash("StrongAdmin@2026!"),
        is_active=True,
    )
    student1 = User(
        email=f"th_s1_{suffix}@test.com",
        name="Arya Stark",
        role="aluno",
        hashed_password=get_password_hash("StrongStudent@2026!"),
        is_active=True,
    )
    student2 = User(
        email=f"th_s2_{suffix}@test.com",
        name="João Silva",
        role="aluno",
        hashed_password=get_password_hash("StrongStudent@2026!"),
        is_active=True,
    )
    db.add_all([admin, student1, student2])
    db.commit()
    for u in (admin, student1, student2):
        db.refresh(u)
        created_user_ids.append(u.id)

    c1 = Course(title=f"Bússola Astrológica {suffix}", is_published=True, order_index=1)
    c2 = Course(title=f"AstroWake {suffix}", is_published=True, order_index=2)
    db.add_all([c1, c2])
    db.commit()
    db.refresh(c1)
    db.refresh(c2)
    created_course_ids.extend([c1.id, c2.id])

    m1 = Module(course_id=c1.id, title="Módulo 01", order_index=1)
    db.add(m1)
    db.commit()
    db.refresh(m1)

    l1 = Lesson(module_id=m1.id, title="Sol na Casa 7", order_index=1)
    db.add(l1)
    db.commit()
    db.refresh(l1)

    now = datetime.now(timezone.utc)
    # Student 1: conversa na aula l1 (2 msgs) + conversa geral no c2 (1 msg)
    msgs = [
        AiTutorMessage(
            user_id=student1.id,
            course_id=c1.id,
            lesson_id=l1.id,
            role="user",
            content="Primeira pergunta sobre Sol na Casa 7",
            cost_brl=0.0,
            created_at=now - timedelta(minutes=20),
        ),
        AiTutorMessage(
            user_id=student1.id,
            course_id=c1.id,
            lesson_id=l1.id,
            role="assistant",
            content="Primeira resposta do Tutor IA sobre Sol na Casa 7",
            cost_brl=0.0025,
            feedback_rating="like",
            created_at=now - timedelta(minutes=19),
        ),
        AiTutorMessage(
            user_id=student1.id,
            course_id=c2.id,
            lesson_id=None,
            role="user",
            content="Dúvida geral sobre AstroWake",
            cost_brl=0.0,
            created_at=now - timedelta(minutes=5),
        ),
        # Student 2: mais antigo que student1
        AiTutorMessage(
            user_id=student2.id,
            course_id=c1.id,
            lesson_id=l1.id,
            role="user",
            content="Pergunta do João sobre Saturno",
            cost_brl=0.0,
            created_at=now - timedelta(hours=2),
        ),
    ]
    db.add_all(msgs)
    db.commit()

    admin_token = create_access_token(data={"sub": str(admin.id), "role": admin.role})
    student_token = create_access_token(data={"sub": str(student1.id), "role": student1.role})

    yield {
        "admin_headers": {"Authorization": f"Bearer {admin_token}"},
        "student_headers": {"Authorization": f"Bearer {student_token}"},
        "student1_id": student1.id,
        "student2_id": student2.id,
        "c1_id": c1.id,
        "c2_id": c2.id,
        "l1_id": l1.id,
        "suffix": suffix,
    }

    try:
        db.query(AiTutorMessage).filter(AiTutorMessage.user_id.in_(created_user_ids)).delete(synchronize_session=False)
        db.query(Course).filter(Course.id.in_(created_course_ids)).delete(synchronize_session=False)
        db.query(User).filter(User.id.in_(created_user_ids)).delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()


def test_history_students_lessons_and_chronological_messages(history_env):
    headers = history_env["admin_headers"]

    # Bloqueio 403 para aluno comum
    res_forbidden = client.get(
        "/api/v1/tutor-ia/admin/history/students",
        headers=history_env["student_headers"],
    )
    assert res_forbidden.status_code == 403

    # Etapa 1: listagem de alunos filtrada por busca
    res_students = client.get(
        f"/api/v1/tutor-ia/admin/history/students?search={history_env['suffix']}",
        headers=headers,
    )
    assert res_students.status_code == 200
    s_data = res_students.json()
    assert s_data["total"] == 2
    # Student 1 teve interação mais recente (-5min) que Student 2 (-2h)
    first_student = s_data["items"][0]
    assert first_student["student_id"] == history_env["student1_id"]
    assert first_student["lessons_count"] == 2
    assert first_student["messages_count"] == 3
    assert first_student["questions_count"] == 2
    assert first_student["total_cost_brl"] == 0.0025

    # Filtro por course_id=c2 traz apenas student1
    res_c2 = client.get(
        f"/api/v1/tutor-ia/admin/history/students?course_id={history_env['c2_id']}&search={history_env['suffix']}",
        headers=headers,
    )
    assert res_c2.status_code == 200
    assert res_c2.json()["total"] == 1
    assert res_c2.json()["items"][0]["student_id"] == history_env["student1_id"]

    # Etapa 2: aulas do student1
    res_lessons = client.get(
        f"/api/v1/tutor-ia/admin/history/students/{history_env['student1_id']}/lessons",
        headers=headers,
    )
    assert res_lessons.status_code == 200
    l_data = res_lessons.json()
    assert l_data["total"] == 2
    assert l_data["items"][0]["lesson_title"] == "Geral do Curso"
    assert l_data["items"][0]["lesson_id"] is None
    assert l_data["items"][1]["lesson_id"] == history_env["l1_id"]
    assert l_data["items"][1]["lesson_title"] == "Sol na Casa 7"
    assert l_data["items"][1]["messages_count"] == 2

    # 404 para aluno inexistente
    assert client.get("/api/v1/tutor-ia/admin/history/students/99999999/lessons", headers=headers).status_code == 404

    # Etapa 3: mensagens da aula l1 em ordem cronológica (pergunta antes da resposta)
    res_msgs = client.get(
        f"/api/v1/tutor-ia/admin/history/students/{history_env['student1_id']}/messages"
        f"?course_id={history_env['c1_id']}&lesson_id={history_env['l1_id']}",
        headers=headers,
    )
    assert res_msgs.status_code == 200
    m_data = res_msgs.json()
    assert m_data["total"] == 2
    assert m_data["context"]["lesson_title"] == "Sol na Casa 7"
    assert m_data["items"][0]["role"] == "user"
    assert "Primeira pergunta" in m_data["items"][0]["content"]
    assert m_data["items"][1]["role"] == "assistant"
    assert "Primeira resposta" in m_data["items"][1]["content"]
    assert m_data["items"][1]["feedback_rating"] == "like"

    # Etapa 3 sem lesson_id: traz conversa Geral do Curso c2
    res_general = client.get(
        f"/api/v1/tutor-ia/admin/history/students/{history_env['student1_id']}/messages"
        f"?course_id={history_env['c2_id']}",
        headers=headers,
    )
    assert res_general.status_code == 200
    g_data = res_general.json()
    assert g_data["total"] == 1
    assert g_data["context"]["lesson_title"] == "Geral do Curso"
    assert "AstroWake" in g_data["items"][0]["content"]


def test_tutor_status_returns_lesson_rag_indexed_status(history_env):
    import json
    from app.models.course import LessonVideo
    from app.models.tutor_ia import AiKnowledgeChunk

    headers = history_env["admin_headers"]
    c1_id = history_env["c1_id"]
    l1_id = history_env["l1_id"]

    res_before = client.get(
        f"/api/v1/tutor-ia/status?course_id={c1_id}&lesson_id={l1_id}",
        headers=headers,
    )
    assert res_before.status_code == 200
    assert res_before.json()["lesson_rag_indexed"] is False
    assert res_before.json()["lesson_rag_chunks_count"] == 0
    assert res_before.json()["lesson_rag_status"] == "missing"

    db = SessionLocal()
    try:
        mod = db.query(Module).filter(Module.course_id == c1_id).first()
        chunk = AiKnowledgeChunk(
            course_id=c1_id,
            module_id=mod.id,
            lesson_id=l1_id,
            chunk_index=0,
            chunk_type="transcript",
            content="Conteúdo indexado de teste.",
            embedding_json=json.dumps([0.0] * 1536),
            token_count=5,
        )
        db.add(chunk)
        db.commit()

        res_after = client.get(
            f"/api/v1/tutor-ia/status?course_id={c1_id}&lesson_id={l1_id}",
            headers=headers,
        )
        assert res_after.status_code == 200
        assert res_after.json()["lesson_rag_indexed"] is True
        assert res_after.json()["lesson_rag_chunks_count"] == 1
        assert res_after.json()["lesson_rag_status"] == "indexed"

        # Adiciona 2 partes sendo apenas 1 transcrita -> status deve virar "partial"
        db.add_all([
            LessonVideo(
                lesson_id=l1_id,
                order_index=0,
                language="pt",
                video_url="https://cdn.exemplo.com/p1.mp4",
                transcript_text="Parte 1 ok",
                transcribed_video_url="https://cdn.exemplo.com/p1.mp4",
            ),
            LessonVideo(
                lesson_id=l1_id,
                order_index=1,
                language="pt",
                video_url="https://cdn.exemplo.com/p2.mp4",
            ),
        ])
        db.commit()

        res_partial = client.get(
            f"/api/v1/tutor-ia/status?course_id={c1_id}&lesson_id={l1_id}",
            headers=headers,
        )
        assert res_partial.status_code == 200
        assert res_partial.json()["lesson_rag_indexed"] is False
        assert res_partial.json()["lesson_rag_status"] == "partial"
        assert res_partial.json()["lesson_parts_count"] == 2
        assert res_partial.json()["lesson_rag_indexed_parts"] == 1
    finally:
        db.query(LessonVideo).filter(LessonVideo.lesson_id == l1_id).delete(synchronize_session=False)
        db.query(AiKnowledgeChunk).filter(AiKnowledgeChunk.lesson_id == l1_id).delete(synchronize_session=False)
        db.commit()
        db.close()
