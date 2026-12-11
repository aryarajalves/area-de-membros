from datetime import datetime, timedelta, timezone

from app.core.config import settings
from app.core.security import get_password_hash
from app.models.user import User
from tests.conftest import TestingSessionLocal, client


def _get_superadmin_headers():
    res = client.post(
        "/api/v1/auth/login",
        json={
            "email": settings.SUPERADMIN_EMAIL,
            "password": settings.SUPERADMIN_PASSWORD,
        },
    )
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def _create_student(email: str, password: str = "Aluno@123456", locked_minutes: int = 0) -> int:
    db = TestingSessionLocal()
    try:
        existing = db.query(User).filter(User.email == email).first()
        if existing:
            db.delete(existing)
            db.commit()

        locked_until = None
        failed_attempts = 0
        if locked_minutes > 0:
            locked_until = (datetime.now(timezone.utc) + timedelta(minutes=locked_minutes)).replace(tzinfo=None)
            failed_attempts = 5

        user = User(
            email=email,
            name="Aluno Bloqueado Teste",
            hashed_password=get_password_hash(password),
            role="aluno",
            is_active=True,
            failed_login_attempts=failed_attempts,
            locked_until=locked_until,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user.id
    finally:
        db.close()


def test_list_users_exposes_lockout_status_and_admin_can_unlock():
    headers = _get_superadmin_headers()
    student_email = "bloqueado.teste@exemplo.com"
    student_id = _create_student(student_email, locked_minutes=10)

    try:
        # 1. Listagem geral informa locked_count >= 1 e marca usuário como bloqueado
        res_list = client.get(f"/api/v1/auth/users?search={student_email}", headers=headers)
        assert res_list.status_code == 200
        body = res_list.json()
        assert body["locked_count"] >= 1
        assert len(body["items"]) == 1
        item = body["items"][0]
        assert item["id"] == student_id
        assert item["is_login_locked"] is True
        assert item["lockout_remaining_minutes"] >= 1
        assert item["failed_login_attempts"] == 5

        # 2. Filtro locked_only=true retorna apenas usuários bloqueados
        res_locked = client.get("/api/v1/auth/users?locked_only=true", headers=headers)
        assert res_locked.status_code == 200
        locked_ids = [u["id"] for u in res_locked.json()["items"]]
        assert student_id in locked_ids

        # 3. Admin/SuperAdmin desbloqueia a conta manualmente
        res_unlock = client.post(f"/api/v1/auth/users/{student_id}/unlock", headers=headers)
        assert res_unlock.status_code == 200
        unlock_data = res_unlock.json()
        assert unlock_data["user_id"] == student_id
        assert unlock_data["is_login_locked"] is False

        # 4. Após desbloqueio, listagem reflete is_login_locked=False e tentativas zeradas
        res_after = client.get(f"/api/v1/auth/users?search={student_email}", headers=headers)
        assert res_after.status_code == 200
        after_item = res_after.json()["items"][0]
        assert after_item["is_login_locked"] is False
        assert after_item["lockout_remaining_minutes"] == 0
        assert after_item["failed_login_attempts"] == 0
    finally:
        db = TestingSessionLocal()
        try:
            u = db.query(User).filter(User.id == student_id).first()
            if u:
                db.delete(u)
                db.commit()
        finally:
            db.close()


def test_unlock_nonexistent_user_returns_404():
    headers = _get_superadmin_headers()
    res = client.post("/api/v1/auth/users/9999999/unlock", headers=headers)
    assert res.status_code == 404


def test_student_cannot_unlock_user_returns_403():
    student_email = "aluno.comum.unlock@exemplo.com"
    student_pass = "Aluno@123456"
    student_id = _create_student(student_email, password=student_pass, locked_minutes=0)

    try:
        login_res = client.post(
            "/api/v1/auth/login",
            json={"email": student_email, "password": student_pass},
        )
        assert login_res.status_code == 200
        student_headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

        res = client.post(f"/api/v1/auth/users/{student_id}/unlock", headers=student_headers)
        assert res.status_code == 403
    finally:
        db = TestingSessionLocal()
        try:
            u = db.query(User).filter(User.id == student_id).first()
            if u:
                db.delete(u)
                db.commit()
        finally:
            db.close()
