import pytest
from sqlalchemy import inspect

from app.core.security import get_password_hash
from app.models.course import Course, UserCourse
from app.models.user import Invite, InviteRedemption, User
from app.services.startup_migrations import run_startup_auto_migrations
from tests.conftest import TestingSessionLocal, client, engine


def _login_headers(email: str, password: str) -> dict:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def _ensure_user(db, email: str, name: str, role: str, password: str) -> User:
    user = db.query(User).filter(User.email == email).first()
    if not user:
        user = User(
            email=email,
            name=name,
            role=role,
            hashed_password=get_password_hash(password),
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    return user


@pytest.fixture
def collective_invite_env():
    db = TestingSessionLocal()
    try:
        admin = _ensure_user(db, "admin_col_inv@test.com", "Admin Col", "admin", "AdminCol123!")
        user_a = _ensure_user(db, "aluno_col_a@test.com", "Aluno Col A", "aluno", "AlunoCol123!")
        user_b = _ensure_user(db, "aluno_col_b@test.com", "Aluno Col B", "aluno", "AlunoCol123!")
        user_c = _ensure_user(db, "aluno_col_c@test.com", "Aluno Col C", "aluno", "AlunoCol123!")

        course = db.query(Course).filter(Course.title == "Curso Convite Coletivo").first()
        if not course:
            course = Course(
                title="Curso Convite Coletivo",
                description="Curso para teste de link coletivo",
                is_published=True,
                is_free=False,
            )
            db.add(course)
            db.commit()
            db.refresh(course)

        db.query(UserCourse).filter(
            UserCourse.user_id.in_([user_a.id, user_b.id, user_c.id]),
            UserCourse.course_id == course.id,
        ).delete(synchronize_session=False)
        db.commit()

        yield {
            "db": db,
            "course": course,
            "user_a": user_a,
            "user_b": user_b,
            "user_c": user_c,
            "admin_headers": _login_headers("admin_col_inv@test.com", "AdminCol123!"),
            "a_headers": _login_headers("aluno_col_a@test.com", "AlunoCol123!"),
            "b_headers": _login_headers("aluno_col_b@test.com", "AlunoCol123!"),
            "c_headers": _login_headers("aluno_col_c@test.com", "AlunoCol123!"),
        }
    finally:
        db.close()


def test_startup_migration_adds_collective_invite_columns_idempotently():
    run_startup_auto_migrations(engine)
    run_startup_auto_migrations(engine)
    inspector = inspect(engine)
    invite_cols = {c["name"] for c in inspector.get_columns("invites")}
    assert "max_uses" in invite_cols
    assert "uses_count" in invite_cols
    assert "allow_existing_users" in invite_cols
    assert "invite_redemptions" in inspector.get_table_names()


def test_collective_invite_limit_idempotent_claim_and_exhaustion(collective_invite_env):
    """
    Convite coletivo (max_uses=2, allow_existing_users=True):
    - Aluno A resgata -> curso liberado, uses_count=1.
    - Aluno A tenta resgatar de novo (duplicado) -> idempotente, uses_count permanece 1.
    - Aluno B resgata -> curso liberado, uses_count=2, esgota o convite.
    - Aluno C tenta resgatar -> bloqueado (HTTP 400).
    """
    env = collective_invite_env
    course_id = env["course"].id

    create_res = client.post(
        "/api/v1/auth/invites",
        json={
            "role": "aluno",
            "duration_hours": 24,
            "course_ids": [course_id],
            "max_uses": 2,
            "allow_existing_users": True,
        },
        headers=env["admin_headers"],
    )
    assert create_res.status_code == 201, create_res.text
    inv = create_res.json()
    token = inv["token"]
    assert inv["max_uses"] == 2
    assert inv["uses_count"] == 0
    assert inv["allow_existing_users"] is True

    # Validação antes do uso
    val_res = client.get(f"/api/v1/auth/invites/validate?token={token}")
    assert val_res.status_code == 200
    assert val_res.json()["valid"] is True
    assert val_res.json()["is_collective"] is True
    assert val_res.json()["allow_existing_users"] is True

    # Aluno A resgata pela 1ª vez
    claim_a1 = client.post("/api/v1/auth/invites/claim", json={"token": token}, headers=env["a_headers"])
    assert claim_a1.status_code == 200, claim_a1.text
    assert claim_a1.json()["already_claimed"] is False
    assert course_id in claim_a1.json()["course_ids"]

    # Aluno A agora acessa o curso
    assert client.get(f"/api/v1/courses/{course_id}", headers=env["a_headers"]).status_code == 200

    # Aluno A tenta resgatar de novo (duplicado) -> idempotente, não consome vaga do Aluno B
    claim_a2 = client.post("/api/v1/auth/invites/claim", json={"token": token}, headers=env["a_headers"])
    assert claim_a2.status_code == 200
    assert claim_a2.json()["already_claimed"] is True

    # Aluno B resgata a 2ª e última vaga
    claim_b = client.post("/api/v1/auth/invites/claim", json={"token": token}, headers=env["b_headers"])
    assert claim_b.status_code == 200
    assert claim_b.json()["already_claimed"] is False
    assert client.get(f"/api/v1/courses/{course_id}", headers=env["b_headers"]).status_code == 200

    # Convite esgotado -> validate retorna valid=False e Aluno C recebe 400
    val_after = client.get(f"/api/v1/auth/invites/validate?token={token}")
    assert val_after.json()["valid"] is False
    assert val_after.json()["already_used"] is True

    claim_c = client.post("/api/v1/auth/invites/claim", json={"token": token}, headers=env["c_headers"])
    assert claim_c.status_code == 400


def test_invite_disallowing_existing_users_rejects_claim(collective_invite_env):
    """Convite com allow_existing_users=False bloqueia resgate por conta existente (HTTP 403)."""
    env = collective_invite_env
    create_res = client.post(
        "/api/v1/auth/invites",
        json={
            "role": "aluno",
            "duration_hours": 24,
            "course_ids": [env["course"].id],
            "max_uses": 0,
            "allow_existing_users": False,
        },
        headers=env["admin_headers"],
    )
    assert create_res.status_code == 201
    token = create_res.json()["token"]
    assert create_res.json()["max_uses"] == 0  # 0 = ilimitado

    claim_res = client.post("/api/v1/auth/invites/claim", json={"token": token}, headers=env["a_headers"])
    assert claim_res.status_code == 403


def test_unlimited_collective_invite_stays_valid_after_multiple_claims(collective_invite_env):
    """Convite ilimitado (max_uses=0) permanece válido mesmo após múltiplos resgates."""
    env = collective_invite_env
    create_res = client.post(
        "/api/v1/auth/invites",
        json={
            "role": "aluno",
            "duration_hours": 0,
            "course_ids": [env["course"].id],
            "max_uses": 0,
            "allow_existing_users": True,
        },
        headers=env["admin_headers"],
    )
    assert create_res.status_code == 201
    token = create_res.json()["token"]

    assert client.post("/api/v1/auth/invites/claim", json={"token": token}, headers=env["a_headers"]).status_code == 200
    assert client.post("/api/v1/auth/invites/claim", json={"token": token}, headers=env["b_headers"]).status_code == 200
    assert client.post("/api/v1/auth/invites/claim", json={"token": token}, headers=env["c_headers"]).status_code == 200

    val_res = client.get(f"/api/v1/auth/invites/validate?token={token}")
    assert val_res.status_code == 200
    assert val_res.json()["valid"] is True
    assert val_res.json()["uses_count"] == 3
