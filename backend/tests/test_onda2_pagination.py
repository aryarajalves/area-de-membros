import json
import uuid
from datetime import datetime, timedelta, timezone

from app.core.security import get_password_hash, create_access_token
from app.models.user import User
from app.models.course import (
    Course,
    Module,
    Lesson,
    UserCourse,
    LessonComment,
    LessonReport,
    LessonNote,
    LessonProgress,
)
from app.models.funnel import Funnel, FunnelExecution
from tests.conftest import TestingSessionLocal, client


def _make_headers(user_id: int) -> dict:
    token = create_access_token(data={"sub": str(user_id)})
    return {"Authorization": f"Bearer {token}"}


def test_lesson_comments_pagination_and_target_resolution():
    db = TestingSessionLocal()
    try:
        suffix = uuid.uuid4().hex[:6]
        student = User(
            name="Aluno Comentarios Pag",
            email=f"comm_pag_{suffix}@teste.com",
            hashed_password=get_password_hash("Pass123!"),
            role="aluno",
            is_active=True,
        )
        db.add(student)
        db.commit()
        db.refresh(student)

        course = Course(title=f"Curso Comm Pag {suffix}", is_published=True)
        db.add(course)
        db.commit()
        db.refresh(course)

        module = Module(title="Mod 1", course_id=course.id, order_index=1)
        db.add(module)
        db.commit()
        db.refresh(module)

        lesson = Lesson(title="Aula 1", module_id=module.id, order_index=1)
        db.add(lesson)
        db.commit()
        db.refresh(lesson)

        db.add(UserCourse(user_id=student.id, course_id=course.id))
        db.commit()

        base_dt = datetime(2026, 10, 1, 10, 0, 0, tzinfo=timezone.utc)
        root_ids = []
        for idx in range(7):
            c = LessonComment(
                lesson_id=lesson.id,
                user_id=student.id,
                content=f"Comentario raiz {idx + 1}",
                created_at=base_dt + timedelta(minutes=idx),
            )
            db.add(c)
            db.commit()
            db.refresh(c)
            root_ids.append(c.id)

        reply = LessonComment(
            lesson_id=lesson.id,
            user_id=student.id,
            parent_id=root_ids[5],
            content="Resposta ao sexto comentario",
            created_at=base_dt + timedelta(minutes=20),
        )
        db.add(reply)
        db.commit()
        db.refresh(reply)

        headers = _make_headers(student.id)
        base_url = f"/api/v1/courses/{course.id}/modules/{module.id}/lessons/{lesson.id}/comments"

        r1 = client.get(f"{base_url}?page=1&limit=5", headers=headers)
        assert r1.status_code == 200
        d1 = r1.json()
        assert d1["total"] == 7
        assert d1["page"] == 1
        assert d1["limit"] == 5
        assert d1["total_pages"] == 2
        assert len(d1["items"]) == 5
        assert [c["id"] for c in d1["items"]] == root_ids[:5]

        r2 = client.get(f"{base_url}?page=2&limit=5", headers=headers)
        assert r2.status_code == 200
        d2 = r2.json()
        assert d2["page"] == 2
        assert [c["id"] for c in d2["items"]] == root_ids[5:]

        # target_comment_id apontando para resposta do 6o comentario deve resolver page=2
        rt = client.get(f"{base_url}?page=1&limit=5&target_comment_id={reply.id}", headers=headers)
        assert rt.status_code == 200
        dt = rt.json()
        assert dt["page"] == 2
        assert any(c["id"] == root_ids[5] for c in dt["items"])

        # limit > 100 rejeitado
        r_bad = client.get(f"{base_url}?limit=101", headers=headers)
        assert r_bad.status_code == 422
    finally:
        db.close()


def test_lesson_reports_pagination_and_sql_filters():
    db = TestingSessionLocal()
    try:
        suffix = uuid.uuid4().hex[:6]
        admin = User(
            name="Admin Relatos Pag",
            email=f"admin_rep_{suffix}@teste.com",
            hashed_password=get_password_hash("Pass123!"),
            role="admin",
            is_active=True,
        )
        student = User(
            name=f"AlvoRelato {suffix}",
            email=f"alvo_{suffix}@teste.com",
            hashed_password=get_password_hash("Pass123!"),
            role="aluno",
            is_active=True,
        )
        db.add_all([admin, student])
        db.commit()
        db.refresh(admin)
        db.refresh(student)

        course = Course(title=f"Curso Rep {suffix}", is_published=True)
        db.add(course)
        db.commit()
        db.refresh(course)

        module = Module(title="Mod Rep", course_id=course.id, order_index=1)
        db.add(module)
        db.commit()
        db.refresh(module)

        lesson = Lesson(title=f"Aula Especial {suffix}", module_id=module.id, order_index=1)
        db.add(lesson)
        db.commit()
        db.refresh(lesson)

        base_dt = datetime(2026, 10, 2, 12, 0, 0, tzinfo=timezone.utc)
        for i in range(7):
            db.add(
                LessonReport(
                    lesson_id=lesson.id,
                    user_id=student.id,
                    issue_type="audio" if i < 6 else "video",
                    description=f"Falha unica {suffix} item {i + 1}",
                    status="resolved" if i == 6 else "open",
                    created_at=base_dt + timedelta(minutes=i),
                )
            )
        db.commit()

        headers = _make_headers(admin.id)

        r1 = client.get(
            f"/api/v1/courses/reports?page=1&limit=5&issue_type=audio&status=open&search={suffix}",
            headers=headers,
        )
        assert r1.status_code == 200
        d1 = r1.json()
        assert d1["total"] == 6
        assert d1["page"] == 1
        assert d1["limit"] == 5
        assert d1["total_pages"] == 2
        assert len(d1["items"]) == 5
        assert d1["pending_count"] >= 6
        assert d1["resolved_count"] >= 1
        assert d1["total_reports"] >= 7

        r2 = client.get(
            f"/api/v1/courses/reports?page=2&limit=5&issue_type=audio&status=open&search={suffix}",
            headers=headers,
        )
        assert r2.status_code == 200
        d2 = r2.json()
        assert d2["page"] == 2
        assert len(d2["items"]) == 1
        assert f"Falha unica {suffix} item 1" in d2["items"][0]["description"]

        r_bad = client.get("/api/v1/courses/reports?limit=101", headers=headers)
        assert r_bad.status_code == 422
    finally:
        db.close()


def test_funnel_executions_pagination_and_filters():
    db = TestingSessionLocal()
    try:
        suffix = uuid.uuid4().hex[:6]
        admin = User(
            name="Admin Funil Pag",
            email=f"admin_fn_{suffix}@teste.com",
            hashed_password=get_password_hash("Pass123!"),
            role="admin",
            is_active=True,
        )
        s1 = User(
            name=f"MariaExec {suffix}",
            email=f"maria_exec_{suffix}@teste.com",
            hashed_password=get_password_hash("Pass123!"),
            role="aluno",
            is_active=True,
        )
        s2 = User(
            name=f"JoaoExec {suffix}",
            email=f"joao_exec_{suffix}@teste.com",
            hashed_password=get_password_hash("Pass123!"),
            role="aluno",
            is_active=True,
        )
        db.add_all([admin, s1, s2])
        db.commit()
        db.refresh(admin)
        db.refresh(s1)
        db.refresh(s2)

        funnel = Funnel(
            name=f"Funil Pag {suffix}",
            flow_data=json.dumps({"nodes": [{"id": "n1", "type": "trigger"}], "edges": []}),
            is_active=True,
        )
        db.add(funnel)
        db.commit()
        db.refresh(funnel)

        base_dt = datetime(2026, 10, 3, 9, 0, 0, tzinfo=timezone.utc)
        for i in range(6):
            db.add(
                FunnelExecution(
                    funnel_id=funnel.id,
                    user_id=s1.id,
                    triggered_by="manual",
                    status="running" if i % 2 == 0 else "completed",
                    started_at=base_dt + timedelta(minutes=i),
                    logs="(Nó n1)",
                )
            )
        db.add(
            FunnelExecution(
                funnel_id=funnel.id,
                user_id=s2.id,
                triggered_by="manual",
                status="completed",
                started_at=base_dt + timedelta(minutes=10),
                logs="(Nó n1)",
            )
        )
        db.commit()

        headers = _make_headers(admin.id)
        base_url = f"/api/v1/funnels/{funnel.id}/executions"

        r1 = client.get(f"{base_url}?page=1&limit=4", headers=headers)
        assert r1.status_code == 200
        d1 = r1.json()
        assert d1["total"] == 7
        assert d1["total_executions"] == 7
        assert d1["running_count"] == 3
        assert d1["completed_count"] == 4
        assert d1["page"] == 1
        assert d1["total_pages"] == 2
        assert len(d1["items"]) == 4
        assert len(d1["executions"]) == 4

        r2 = client.get(f"{base_url}?page=2&limit=4", headers=headers)
        assert r2.status_code == 200
        d2 = r2.json()
        assert len(d2["items"]) == 3

        r_search = client.get(f"{base_url}?search=MariaExec&status=running&limit=10", headers=headers)
        assert r_search.status_code == 200
        ds = r_search.json()
        assert ds["total"] == 3
        assert all(item["user_id"] == s1.id and item["status"] == "running" for item in ds["items"])

        r_bad = client.get(f"{base_url}?limit=101", headers=headers)
        assert r_bad.status_code == 422
    finally:
        db.close()


def test_lesson_notes_pagination():
    db = TestingSessionLocal()
    try:
        suffix = uuid.uuid4().hex[:6]
        student = User(
            name="Aluno Notas Pag",
            email=f"notes_pag_{suffix}@teste.com",
            hashed_password=get_password_hash("Pass123!"),
            role="aluno",
            is_active=True,
        )
        other_student = User(
            name="Outro Aluno Notas",
            email=f"notes_other_{suffix}@teste.com",
            hashed_password=get_password_hash("Pass123!"),
            role="aluno",
            is_active=True,
        )
        db.add_all([student, other_student])
        db.commit()
        db.refresh(student)
        db.refresh(other_student)

        course = Course(title=f"Curso Notas {suffix}", is_published=True)
        db.add(course)
        db.commit()
        db.refresh(course)

        module = Module(title="Mod Notas", course_id=course.id, order_index=1)
        db.add(module)
        db.commit()
        db.refresh(module)

        lesson = Lesson(title="Aula Notas", module_id=module.id, order_index=1)
        db.add(lesson)
        db.commit()
        db.refresh(lesson)

        db.add_all([
            UserCourse(user_id=student.id, course_id=course.id),
            UserCourse(user_id=other_student.id, course_id=course.id),
        ])
        db.commit()

        base_dt = datetime(2026, 10, 4, 8, 0, 0, tzinfo=timezone.utc)
        for i in range(7):
            db.add(
                LessonNote(
                    lesson_id=lesson.id,
                    user_id=student.id,
                    content=f"Nota {i + 1}",
                    created_at=base_dt + timedelta(minutes=i),
                )
            )
        db.add(LessonNote(lesson_id=lesson.id, user_id=other_student.id, content="Nota secreta outro"))
        db.commit()

        headers = _make_headers(student.id)
        base_url = f"/api/v1/courses/{course.id}/lessons/{lesson.id}/notes"

        r1 = client.get(f"{base_url}?page=1&limit=5", headers=headers)
        assert r1.status_code == 200
        d1 = r1.json()
        assert d1["total"] == 7
        assert d1["page"] == 1
        assert d1["limit"] == 5
        assert d1["total_pages"] == 2
        assert [n["content"] for n in d1["items"]] == ["Nota 7", "Nota 6", "Nota 5", "Nota 4", "Nota 3"]

        r2 = client.get(f"{base_url}?page=2&limit=5", headers=headers)
        assert r2.status_code == 200
        d2 = r2.json()
        assert [n["content"] for n in d2["items"]] == ["Nota 2", "Nota 1"]

        r_bad = client.get(f"{base_url}?limit=101", headers=headers)
        assert r_bad.status_code == 422
    finally:
        db.close()


def test_student_course_history_pagination():
    db = TestingSessionLocal()
    try:
        suffix = uuid.uuid4().hex[:6]
        admin = User(
            name="Admin Hist Pag",
            email=f"admin_hist_{suffix}@teste.com",
            hashed_password=get_password_hash("Pass123!"),
            role="admin",
            is_active=True,
        )
        student = User(
            name="Aluno Hist Pag",
            email=f"st_hist_{suffix}@teste.com",
            hashed_password=get_password_hash("Pass123!"),
            role="aluno",
            is_active=True,
        )
        db.add_all([admin, student])
        db.commit()
        db.refresh(admin)
        db.refresh(student)

        course = Course(title=f"Curso Hist {suffix}", is_published=True)
        db.add(course)
        db.commit()
        db.refresh(course)

        mod = Module(title="Modulo Unico", course_id=course.id, order_index=1)
        db.add(mod)
        db.commit()
        db.refresh(mod)

        base_dt = datetime(2026, 10, 5, 14, 0, 0, tzinfo=timezone.utc)
        for i in range(7):
            l = Lesson(title=f"Aula Hist {i + 1}", module_id=mod.id, order_index=i + 1)
            db.add(l)
            db.commit()
            db.refresh(l)
            db.add(
                LessonProgress(
                    user_id=student.id,
                    lesson_id=l.id,
                    is_completed=True,
                    completed_at=base_dt + timedelta(minutes=i),
                )
            )
        db.commit()

        headers = _make_headers(admin.id)
        base_url = f"/api/v1/students/{student.id}/courses/{course.id}/history"

        r1 = client.get(f"{base_url}?page=1&limit=5", headers=headers)
        assert r1.status_code == 200
        d1 = r1.json()
        assert d1["total"] == 7
        assert d1["page"] == 1
        assert d1["total_pages"] == 2
        assert len(d1["items"]) == 5
        assert d1["items"][0]["lesson_title"] == "Aula Hist 7"
        assert d1["items"][0]["module_order"] == 1
        assert d1["items"][0]["module_title"] == "Modulo Unico"

        r2 = client.get(f"{base_url}?page=2&limit=5", headers=headers)
        assert r2.status_code == 200
        d2 = r2.json()
        assert [item["lesson_title"] for item in d2["items"]] == ["Aula Hist 2", "Aula Hist 1"]

        r_bad = client.get(f"{base_url}?limit=101", headers=headers)
        assert r_bad.status_code == 422
    finally:
        db.close()
