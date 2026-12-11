"""Testes unitários para o serviço e endpoints de Auditoria de Integridade e Velocidade de Cursos."""
from fastapi.testclient import TestClient

from app.core.database import Base
from app.core.security import create_access_token, get_password_hash
from app.main import app
from app.models.course import Course, Lesson, LessonProgress, Module, QuizOption, QuizQuestion
from app.models.user import User
from tests.conftest import TestingSessionLocal, engine

client = TestClient(app)


def _auth_header(user_id: int, token_version: int = 1) -> dict:
    token = create_access_token(data={"sub": str(user_id), "token_version": token_version})
    return {"Authorization": f"Bearer {token}"}


def test_course_health_audit_run_history_and_delete():
    Base.metadata.create_all(bind=engine)
    db_session = TestingSessionLocal()
    try:
        superadmin = User(
            email="audit_super@example.com",
            name="Super Audit",
            hashed_password=get_password_hash("SenhaForte123!"),
            role="superadmin",
            is_active=True,
            token_version=1,
        )
        student = User(
            email="audit_aluno@example.com",
            name="Aluno Audit",
            hashed_password=get_password_hash("SenhaForte123!"),
            role="aluno",
            is_active=True,
            token_version=1,
        )
        db_session.add_all([superadmin, student])
        db_session.flush()

        course = Course(title="Curso Auditoria Teste", description="Desc", is_published=True)
        db_session.add(course)
        db_session.flush()

        module = Module(course_id=course.id, title="Módulo 1", order_index=0)
        db_session.add(module)
        db_session.flush()

        bad_video = Lesson(module_id=module.id, title="Aula Sem Vídeo", content_type="video", video_url=None, order_index=0)
        good_text = Lesson(module_id=module.id, title="Aula Texto OK", content_type="text", text_content="Conteúdo válido", order_index=1)
        quiz_lesson = Lesson(module_id=module.id, title="Quiz Sem Correta", content_type="quiz", order_index=2)
        db_session.add_all([bad_video, good_text, quiz_lesson])
        db_session.flush()

        question = QuizQuestion(lesson_id=quiz_lesson.id, question="Pergunta 1?")
        db_session.add(question)
        db_session.flush()
        db_session.add(QuizOption(question_id=question.id, option_text="Errada", is_correct=False))
        db_session.commit()

        # Aluno comum não pode acessar
        forbidden_res = client.post(
            "/api/v1/course-audit/run",
            json={"course_id": course.id, "check_media_urls": False, "simulate_completion": True},
            headers=_auth_header(student.id),
        )
        assert forbidden_res.status_code == 403

        # Superadmin executa auditoria pontual com simulação de conclusão
        res = client.post(
            "/api/v1/course-audit/run",
            json={"course_id": course.id, "check_media_urls": False, "simulate_completion": True},
            headers=_auth_header(superadmin.id),
        )
        assert res.status_code == 200
        data = res.json()
        assert data["scope"] == "single"
        assert data["target_course_id"] == course.id
        assert data["total_lessons"] == 3
        assert data["healthy_lessons"] == 1
        assert data["error_count"] >= 1
        assert data["warning_count"] >= 1
        assert data["status"] == "critical"
        assert data["total_sql_queries"] > 0
        assert data["perf_metrics"]["completion_simulation"]["tested"] is True
        assert data["perf_metrics"]["completion_simulation"]["ok"] is True
        assert "integrations" in data["perf_metrics"]["platform_checks"]
        assert len(data["perf_metrics"]["platform_checks"]["checklist"]) >= 6
        assert all(issue.get("recommendation") for issue in data["issues"])

        # Garante que a simulação fez rollback e não sujou LessonProgress
        assert db_session.query(LessonProgress).filter(LessonProgress.lesson_id == bad_video.id).count() == 0

        # Histórico paginado
        hist_res = client.get("/api/v1/course-audit/history?page=1&limit=10", headers=_auth_header(superadmin.id))
        assert hist_res.status_code == 200
        hist = hist_res.json()
        assert hist["total"] >= 1
        assert any(item["id"] == data["id"] for item in hist["items"])

        # Lista de cursos disponíveis
        courses_res = client.get("/api/v1/course-audit/courses", headers=_auth_header(superadmin.id))
        assert courses_res.status_code == 200
        assert any(c["id"] == course.id for c in courses_res.json())

        # Anexa relatório de varredura de interface (telas e botões da barra lateral)
        ui_payload = {
            "total_sections": 2,
            "passed_sections": 1,
            "failed_sections": 1,
            "total_buttons_tested": 5,
            "duration_ms": 1420.5,
            "sections": [
                {
                    "id": "courses",
                    "label": "Cursos",
                    "status": "ok",
                    "duration_ms": 620.0,
                    "buttons_tested": 3,
                    "tested_buttons": ["Todos", "Em andamento", "Concluídos"],
                    "api_errors": [],
                    "js_errors": [],
                },
                {
                    "id": "funnels",
                    "label": "Funis de Mensagens",
                    "status": "error",
                    "duration_ms": 800.5,
                    "buttons_tested": 2,
                    "tested_buttons": ["Ativos", "Rascunhos"],
                    "api_errors": ["GET /api/v1/funnels → HTTP 500"],
                    "js_errors": [],
                },
            ],
        }
        patch_forbidden = client.patch(
            f"/api/v1/course-audit/history/{data['id']}/ui-audit",
            json=ui_payload,
            headers=_auth_header(student.id),
        )
        assert patch_forbidden.status_code == 403

        patch_res = client.patch(
            f"/api/v1/course-audit/history/{data['id']}/ui-audit",
            json=ui_payload,
            headers=_auth_header(superadmin.id),
        )
        assert patch_res.status_code == 200
        patched = patch_res.json()
        assert patched["perf_metrics"]["ui_audit"]["total_sections"] == 2
        assert patched["perf_metrics"]["ui_audit"]["total_buttons_tested"] == 5
        assert any(i.get("category") == "ui_audit" and "HTTP 500" in i.get("message", "") for i in patched["issues"])
        assert any(c.get("id") == "ui_sidebar_audit" and c.get("status") == "error" for c in patched["perf_metrics"]["platform_checks"]["checklist"])

        # Exclusão do registro
        del_res = client.delete(f"/api/v1/course-audit/history/{data['id']}", headers=_auth_header(superadmin.id))
        assert del_res.status_code == 200
        hist_after = client.get("/api/v1/course-audit/history?page=1&limit=10", headers=_auth_header(superadmin.id)).json()
        assert not any(item["id"] == data["id"] for item in hist_after["items"])
    finally:
        db_session.close()
