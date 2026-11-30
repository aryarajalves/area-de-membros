from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from app.core.config import settings
from app.core.security import create_access_token, get_password_hash
from app.models.backup import BackupHistory
from app.models.course import Course, CourseSalesClick
from app.models.event import Event, EventAttendee
from app.models.user import Invite, User
from tests.conftest import TestingSessionLocal, client


def _get_super_headers():
    res = client.post(
        "/api/v1/auth/login",
        json={"email": settings.SUPERADMIN_EMAIL, "password": settings.SUPERADMIN_PASSWORD},
    )
    assert res.status_code == 200, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_users_and_invites_real_pagination_and_max_limit():
    db = TestingSessionLocal()
    try:
        for i in range(1, 26):
            email = f"onda1_user_{i:02d}@test.com"
            if not db.query(User).filter(User.email == email).first():
                db.add(
                    User(
                        email=email,
                        name=f"Onda1 User {i:02d}",
                        hashed_password=get_password_hash("SenhaForte123!"),
                        role="aluno",
                        phone=f"+55 (85) 99999-{i:04d}",
                        is_active=True,
                    )
                )
        for i in range(1, 24):
            tok = f"onda1_inv_tok_{i:02d}"
            if not db.query(Invite).filter(Invite.token == tok).first():
                db.add(
                    Invite(
                        token=tok,
                        role="aluno",
                        is_used=(i % 2 == 0),
                        expires_at=datetime.now(timezone.utc) + timedelta(hours=24),
                    )
                )
        db.commit()
    finally:
        db.close()

    headers = _get_super_headers()

    # Users página 1 e página 2
    r_u1 = client.get("/api/v1/auth/users?page=1&limit=20", headers=headers)
    assert r_u1.status_code == 200
    u1 = r_u1.json()
    assert len(u1["items"]) == 20
    assert u1["total"] >= 25
    assert u1["page"] == 1
    assert u1["limit"] == 20
    assert u1["total_pages"] >= 2

    r_u2 = client.get("/api/v1/auth/users?page=2&limit=20", headers=headers)
    assert r_u2.status_code == 200
    u2 = r_u2.json()
    assert u2["page"] == 2
    assert len(u2["items"]) >= 5
    assert {x["id"] for x in u1["items"]}.isdisjoint({x["id"] for x in u2["items"]})

    # Busca no banco por DDD/nome
    r_search = client.get("/api/v1/auth/users?page=1&limit=20&search=Onda1%20User%2025", headers=headers)
    assert r_search.status_code == 200
    assert r_search.json()["total"] == 1
    assert r_search.json()["items"][0]["email"] == "onda1_user_25@test.com"

    # Rejeita limit > 100
    assert client.get("/api/v1/auth/users?page=1&limit=150", headers=headers).status_code == 422

    # Invites página 1 e filtro status
    r_i1 = client.get("/api/v1/auth/invites?page=1&limit=20", headers=headers)
    assert r_i1.status_code == 200
    i1 = r_i1.json()
    assert len(i1["items"]) == 20
    assert i1["total"] >= 23
    assert i1["total_pages"] >= 2

    r_i_used = client.get("/api/v1/auth/invites?page=1&limit=20&status=used", headers=headers)
    assert r_i_used.status_code == 200
    assert all(inv["is_used"] is True for inv in r_i_used.json()["items"])
    assert client.get("/api/v1/auth/invites?page=1&limit=200", headers=headers).status_code == 422


def test_sales_clicks_event_attendees_online_users_and_backups_pagination():
    db = TestingSessionLocal()
    try:
        course = Course(
            title="Curso Paginação Onda1",
            description="Teste",
            sales_page_url="https://exemplo.com/curso",
            is_published=True,
        )
        event = Event(
            title="Evento Paginação Onda1",
            description="Teste",
            start_time=datetime.now(timezone.utc) + timedelta(days=1),
            target_type="all",
            is_active=True,
        )
        db.add_all([course, event])
        db.commit()
        db.refresh(course)
        db.refresh(event)

        user_ids = []
        for i in range(1, 13):
            email = f"onda1_lead_{i:02d}@test.com"
            u = db.query(User).filter(User.email == email).first()
            if not u:
                u = User(
                    email=email,
                    name=f"Lead Onda1 {i:02d}",
                    hashed_password=get_password_hash("SenhaForte123!"),
                    role="aluno",
                    is_active=True,
                )
                db.add(u)
                db.commit()
                db.refresh(u)
            user_ids.append(u.id)
            db.add(CourseSalesClick(course_id=course.id, user_id=u.id))
            db.add(EventAttendee(event_id=event.id, user_id=u.id))

        for i in range(1, 8):
            db.add(
                BackupHistory(
                    filename=f"onda1_bkp_{i}.dump.gz",
                    s3_key=f"backups/onda1_bkp_{i}.dump.gz",
                    file_size_bytes=1024 * i,
                    backup_type="manual" if i % 2 == 0 else "automatic",
                    status="success",
                )
            )
        db.commit()
        course_id = course.id
        event_id = event.id
    finally:
        db.close()

    headers = _get_super_headers()

    # 1. Sales clicks paginados por lead (limit=6 -> 2 páginas para 12 leads)
    sc1 = client.get(f"/api/v1/courses/{course_id}/sales-clicks?page=1&limit=6", headers=headers)
    assert sc1.status_code == 200
    sc1_data = sc1.json()
    assert sc1_data["total"] == 12
    assert sc1_data["total_clicks"] == 12
    assert sc1_data["total_pages"] == 2
    assert len(sc1_data["clicks"]) == 6

    sc2 = client.get(f"/api/v1/courses/{course_id}/sales-clicks?page=2&limit=6", headers=headers)
    assert sc2.status_code == 200
    assert len(sc2.json()["clicks"]) == 6
    assert client.get(f"/api/v1/courses/{course_id}/sales-clicks?page=1&limit=101", headers=headers).status_code == 422

    # 2. Event attendees paginados (limit=5 -> 3 páginas para 12 participantes)
    ev1 = client.get(f"/api/v1/events/{event_id}/attendees?page=1&limit=5", headers=headers)
    assert ev1.status_code == 200
    assert ev1.json()["total"] == 12
    assert ev1.json()["total_pages"] == 3
    assert len(ev1.json()["items"]) == 5

    ev3 = client.get(f"/api/v1/events/{event_id}/attendees?page=3&limit=5", headers=headers)
    assert ev3.status_code == 200
    assert len(ev3.json()["items"]) == 2
    assert client.get(f"/api/v1/events/{event_id}/attendees?page=1&limit=120", headers=headers).status_code == 422

    # 3. Online users paginados (limit=10 -> 2 páginas para 12 usuários)
    with patch("app.api.v1.endpoints.presence.get_online_user_ids", return_value=set(user_ids)):
        on1 = client.get("/api/v1/presence/online-users?page=1&limit=10", headers=headers)
        assert on1.status_code == 200
        on1_data = on1.json()
        assert on1_data["total"] == 12
        assert on1_data["total_pages"] == 2
        assert on1_data["summary"]["students_online"] == 12
        assert len(on1_data["items"]) == 10

        on2 = client.get("/api/v1/presence/online-users?page=2&limit=10", headers=headers)
        assert on2.status_code == 200
        assert len(on2.json()["items"]) == 2

    # 4. Backups list paginados + dashboard stats via SQL
    bk1 = client.get("/api/v1/backups/list?page=1&limit=5", headers=headers)
    assert bk1.status_code == 200
    assert bk1.json()["total"] >= 7
    assert len(bk1.json()["items"]) == 5
    assert bk1.json()["total_pages"] >= 2

    bk_stats = client.get("/api/v1/backups/dashboard-stats", headers=headers)
    assert bk_stats.status_code == 200
    assert bk_stats.json()["current_count"] >= 7
    assert bk_stats.json()["total_bytes_used"] >= 1024 * 28
