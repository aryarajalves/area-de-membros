import pytest
from fastapi.testclient import TestClient

from app.core.database import SessionLocal
from app.core.security import create_access_token, get_password_hash
from app.main import app
from app.models.user import User


@pytest.fixture()
def client():
    return TestClient(app)


@pytest.fixture()
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def _auth_header(user: User) -> dict:
    token = create_access_token(data={"sub": str(user.id), "role": user.role})
    return {"Authorization": f"Bearer {token}"}


def _create_user(db, email: str, name: str, role: str = "aluno", active: bool = False, limit=None) -> User:
    user = User(
        name=name,
        email=email,
        hashed_password=get_password_hash("SenhaForte123!"),
        role=role,
        is_active=True,
        ai_tutor_active=active,
        ai_tutor_custom_monthly_limit=limit,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def test_bulk_update_selected_students_preserves_status_and_ignores_admins(client, db):
    admin = _create_user(db, "admin.bulk@test.com", "Admin Bulk", role="admin")
    s1 = _create_user(db, "aluno1.bulk@test.com", "Aluno Um", active=True, limit=5)
    s2 = _create_user(db, "aluno2.bulk@test.com", "Aluno Dois", active=False, limit=None)
    s3 = _create_user(db, "aluno3.bulk@test.com", "Aluno Três", active=False, limit=2)

    res = client.put(
        "/api/v1/tutor-ia/students/bulk",
        headers=_auth_header(admin),
        json={
            "student_ids": [s1.id, s2.id, admin.id],
            "apply_to_all_students": False,
            "ai_tutor_active": None,
            "limit_mode": "custom",
            "custom_monthly_limit": 15,
        },
    )
    assert res.status_code == 200, res.text
    assert res.json()["updated_count"] == 2

    db.refresh(s1)
    db.refresh(s2)
    db.refresh(s3)
    db.refresh(admin)

    assert s1.ai_tutor_active is True and s1.ai_tutor_custom_monthly_limit == 15
    assert s2.ai_tutor_active is False and s2.ai_tutor_custom_monthly_limit == 15
    assert s3.ai_tutor_active is False and s3.ai_tutor_custom_monthly_limit == 2
    assert admin.ai_tutor_custom_monthly_limit is None


def test_bulk_update_all_students_vip_and_global_reset(client, db):
    admin = _create_user(db, "super.bulk@test.com", "Super Bulk", role="superadmin")
    s1 = _create_user(db, "all1.bulk@test.com", "All 1", active=False, limit=3)
    s2 = _create_user(db, "all2.bulk@test.com", "All 2", active=False, limit=7)

    res_vip = client.put(
        "/api/v1/tutor-ia/students/bulk",
        headers=_auth_header(admin),
        json={
            "apply_to_all_students": True,
            "ai_tutor_active": True,
            "limit_mode": "vip",
        },
    )
    assert res_vip.status_code == 200
    assert res_vip.json()["updated_count"] >= 2

    db.refresh(s1)
    db.refresh(s2)
    assert s1.ai_tutor_active is True and s1.ai_tutor_custom_monthly_limit == -1
    assert s2.ai_tutor_active is True and s2.ai_tutor_custom_monthly_limit == -1

    res_global = client.put(
        "/api/v1/tutor-ia/students/bulk",
        headers=_auth_header(admin),
        json={
            "student_ids": [s1.id],
            "apply_to_all_students": False,
            "ai_tutor_active": False,
            "limit_mode": "global",
        },
    )
    assert res_global.status_code == 200
    db.refresh(s1)
    assert s1.ai_tutor_active is False and s1.ai_tutor_custom_monthly_limit is None


def test_bulk_update_validation_and_student_forbidden(client, db):
    admin = _create_user(db, "admin2.bulk@test.com", "Admin 2", role="admin")
    student = _create_user(db, "student.bulk@test.com", "Aluno Comum", role="aluno")

    r_keep = client.put(
        "/api/v1/tutor-ia/students/bulk",
        headers=_auth_header(admin),
        json={"student_ids": [student.id], "ai_tutor_active": None, "limit_mode": "keep"},
    )
    assert r_keep.status_code == 400

    r_missing_limit = client.put(
        "/api/v1/tutor-ia/students/bulk",
        headers=_auth_header(admin),
        json={"student_ids": [student.id], "ai_tutor_active": True, "limit_mode": "custom"},
    )
    assert r_missing_limit.status_code == 400

    r_empty = client.put(
        "/api/v1/tutor-ia/students/bulk",
        headers=_auth_header(admin),
        json={"student_ids": [], "ai_tutor_active": True, "limit_mode": "keep"},
    )
    assert r_empty.status_code == 400

    r_forbidden = client.put(
        "/api/v1/tutor-ia/students/bulk",
        headers=_auth_header(student),
        json={"student_ids": [student.id], "ai_tutor_active": True, "limit_mode": "keep"},
    )
    assert r_forbidden.status_code == 403
