"""Testes de integração e cenários de risco para comentários nas avaliações e Ranking de Aulas."""

import uuid
from fastapi.testclient import TestClient

from app.core.database import Base
from app.core.security import create_access_token, get_password_hash
from app.main import app
from app.models.course import (
    Course,
    Lesson,
    LessonComment,
    LessonProgress,
    LessonRating,
    LessonReport,
    Module,
    UserCourse,
)
from app.models.tutor_ia import AiTutorMessage
from app.models.user import User
from tests.conftest import TestingSessionLocal, engine

client = TestClient(app)


def _auth(user_id: int) -> dict:
    token = create_access_token(data={"sub": str(user_id), "token_version": 1})
    return {"Authorization": f"Bearer {token}"}


def _make_user(db, role: str, name: str) -> User:
    user = User(
        email=f"{role}_{uuid.uuid4().hex[:8]}@example.com",
        name=name,
        hashed_password=get_password_hash("SenhaForte123!"),
        role=role,
        is_active=True,
        token_version=1,
    )
    db.add(user)
    db.flush()
    return user


def test_rating_optional_comment_lifecycle_and_admin_detail():
    """Aluno salva avaliação com comentário opcional, edita, e admin visualiza nos detalhes."""
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        admin = _make_user(db, "admin", "Admin Ranking")
        aluno = _make_user(db, "aluno", "João Comentador")

        course = Course(title="Curso Comentário", is_published=True)
        db.add(course)
        db.flush()
        mod = Module(course_id=course.id, title="Módulo 1", order_index=0)
        db.add(mod)
        db.flush()
        lesson = Lesson(module_id=mod.id, title="Aula com Comentário", content_type="video", order_index=0)
        db.add(lesson)
        db.add(UserCourse(user_id=aluno.id, course_id=course.id))
        db.commit()

        # Salva nota 5 com comentário opcional
        res_post = client.post(
            f"/api/v1/courses/{course.id}/lessons/{lesson.id}/rating",
            headers=_auth(aluno.id),
            json={"rating": 5, "comment": "  Explicação muito clara e objetiva!  "},
        )
        assert res_post.status_code == 200
        body = res_post.json()
        assert body["user_rating"] == 5
        assert body["user_comment"] == "Explicação muito clara e objetiva!"

        # GET rating retorna user_comment persistido
        res_get = client.get(
            f"/api/v1/courses/{course.id}/lessons/{lesson.id}/rating",
            headers=_auth(aluno.id),
        )
        assert res_get.status_code == 200
        assert res_get.json()["user_comment"] == "Explicação muito clara e objetiva!"

        # Admin vê o comentário na listagem de avaliações da aula
        res_detail = client.get(
            f"/api/v1/courses/{course.id}/lessons/{lesson.id}/ratings",
            headers=_auth(admin.id),
        )
        assert res_detail.status_code == 200
        items = res_detail.json()["items"]
        assert len(items) == 1
        assert items[0]["comment"] == "Explicação muito clara e objetiva!"
    finally:
        db.close()


def test_lessons_ranking_requires_manager_and_handles_bayesian_score_and_signals():
    """Valida permissão, score ponderado (5 votos 4.8 > 1 voto 5.0), sinais pedagógicos e filtro de alertas."""
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        admin = _make_user(db, "admin", "Admin Gestor")
        students = [_make_user(db, "aluno", f"Aluno {i}") for i in range(6)]

        course = Course(title="Curso Principal Ranking", is_published=True)
        db.add(course)
        db.flush()
        mod = Module(course_id=course.id, title="Módulo Core", order_index=0)
        db.add(mod)
        db.flush()

        lesson_consistent = Lesson(module_id=mod.id, title="Aula Consistente", content_type="video", order_index=0)
        lesson_one_vote = Lesson(module_id=mod.id, title="Aula Um Voto", content_type="video", order_index=1)
        lesson_alert = Lesson(module_id=mod.id, title="Aula Com Problemas", content_type="video", order_index=2)
        db.add_all([lesson_consistent, lesson_one_vote, lesson_alert])
        db.flush()

        # Aula Consistente: 5 votos (quatro 5★ e um 4★ => média 4.8, 5 votos)
        ratings_consistent = [5, 5, 5, 5, 4]
        for idx, val in enumerate(ratings_consistent):
            db.add(
                LessonRating(
                    lesson_id=lesson_consistent.id,
                    user_id=students[idx].id,
                    rating=val,
                    comment="Excelente aula!" if idx == 0 else None,
                )
            )
            db.add(LessonProgress(lesson_id=lesson_consistent.id, user_id=students[idx].id, is_completed=True))

        # Aula Um Voto: 1 voto de 5★
        db.add(LessonRating(lesson_id=lesson_one_vote.id, user_id=students[0].id, rating=5))

        # Aula Com Problemas: nota baixa (2★) + 1 relato aberto + Tutor IA
        db.add(
            LessonRating(
                lesson_id=lesson_alert.id,
                user_id=students[0].id,
                rating=2,
                comment="Áudio ficou baixo na metade.",
            )
        )
        db.add(
            LessonReport(
                lesson_id=lesson_alert.id,
                user_id=students[1].id,
                issue_type="audio",
                description="Áudio baixo",
                status="open",
            )
        )
        db.add(LessonComment(lesson_id=lesson_consistent.id, user_id=students[0].id, content="Show!"))
        db.add(
            AiTutorMessage(
                user_id=students[0].id,
                course_id=course.id,
                lesson_id=lesson_consistent.id,
                role="assistant",
                content="Resposta do tutor",
                feedback_rating="like",
            )
        )
        db.commit()

        # 1. Aluno comum não acessa ranking
        res_forbidden = client.get("/api/v1/courses/lessons-ranking", headers=_auth(students[0].id))
        assert res_forbidden.status_code == 403

        # 2. Score ponderado: Aula Consistente (4.8 com 5 votos) vence Aula Um Voto (5.0 com 1 voto)
        res_best = client.get(
            f"/api/v1/courses/lessons-ranking?course_id={course.id}&sort_by=weighted_score",
            headers=_auth(admin.id),
        )
        assert res_best.status_code == 200
        data_best = res_best.json()
        assert data_best["summary"]["alert_lessons_count"] >= 1
        ids_order = [item["lesson_id"] for item in data_best["items"]]
        assert ids_order.index(lesson_consistent.id) < ids_order.index(lesson_one_vote.id)

        consistent_item = next(i for i in data_best["items"] if i["lesson_id"] == lesson_consistent.id)
        assert consistent_item["completions_count"] == 5
        assert consistent_item["lesson_comments_count"] == 1
        assert consistent_item["tutor_questions_count"] == 1
        assert consistent_item["tutor_likes_count"] == 1
        assert len(consistent_item["recent_rating_comments"]) == 1

        # 3. Filtro only_alerts + sort_by=worst traz Aula Com Problemas primeiro
        res_alerts = client.get(
            f"/api/v1/courses/lessons-ranking?course_id={course.id}&only_alerts=true&sort_by=worst",
            headers=_auth(admin.id),
        )
        assert res_alerts.status_code == 200
        alert_items = res_alerts.json()["items"]
        assert len(alert_items) == 1
        assert alert_items[0]["lesson_id"] == lesson_alert.id
        assert alert_items[0]["is_alert"] is True
        assert alert_items[0]["open_reports_count"] == 1

        # 4. Filtro only_with_comments=true exclui Aula Um Voto (sem comentário)
        res_comments = client.get(
            f"/api/v1/courses/lessons-ranking?course_id={course.id}&only_with_comments=true",
            headers=_auth(admin.id),
        )
        assert res_comments.status_code == 200
        comment_ids = {i["lesson_id"] for i in res_comments.json()["items"]}
        assert lesson_consistent.id in comment_ids
        assert lesson_alert.id in comment_ids
        assert lesson_one_vote.id not in comment_ids
    finally:
        db.close()


def test_lessons_ranking_empty_search_returns_zero_items():
    """Cenário de limite: busca sem correspondência retorna lista vazia e paginação válida."""
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        admin = _make_user(db, "admin", "Admin Vazio")
        db.commit()
        res = client.get(
            "/api/v1/courses/lessons-ranking?search=__inexistente_xyz_999__",
            headers=_auth(admin.id),
        )
        assert res.status_code == 200
        data = res.json()
        assert data["items"] == []
        assert data["total"] == 0
        assert data["total_pages"] == 1
    finally:
        db.close()
