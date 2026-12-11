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


def _create_user(email: str, name: str, phone: str = "+55 (85) 99999-0000") -> int:
    db = TestingSessionLocal()
    try:
        existing = db.query(User).filter(User.email == email).first()
        if existing:
            db.delete(existing)
            db.commit()
        user = User(
            email=email,
            name=name,
            phone=phone,
            hashed_password=get_password_hash("Aluno@123456"),
            role="aluno",
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user.id
    finally:
        db.close()


def _delete_user_by_id(user_id: int):
    db = TestingSessionLocal()
    try:
        u = db.query(User).filter(User.id == user_id).first()
        if u:
            db.delete(u)
            db.commit()
    finally:
        db.close()


def test_admin_can_update_user_name_email_and_phone():
    headers = _get_superadmin_headers()
    u1_id = _create_user("antigo.email@exemplo.com", "Nome Antigo", "+55 (85) 90000-0001")
    u2_id = _create_user("existente.email@exemplo.com", "Outro Aluno", "+55 (85) 90000-0002")

    try:
        # 1. Atualiza nome, e-mail e telefone com sucesso
        res = client.patch(
            f"/api/v1/auth/users/{u1_id}",
            json={
                "role": "aluno",
                "name": "Nome Corrigido",
                "email": "Novo.Email@Exemplo.com",
                "phone": "+55 (11) 98888-7777",
            },
            headers=headers,
        )
        assert res.status_code == 200
        body = res.json()
        assert body["name"] == "Nome Corrigido"
        assert body["email"] == "novo.email@exemplo.com"
        assert body["phone"] == "+55 (11) 98888-7777"

        # 2. Tenta trocar para e-mail já usado por outro usuário -> 400
        res_dup = client.patch(
            f"/api/v1/auth/users/{u1_id}",
            json={
                "role": "aluno",
                "name": "Nome Corrigido",
                "email": "existente.email@exemplo.com",
            },
            headers=headers,
        )
        assert res_dup.status_code == 400
        assert "já está em uso" in res_dup.json()["detail"]

        # 3. Tenta enviar nome curto demais (< 2 chars) -> 400
        res_short = client.patch(
            f"/api/v1/auth/users/{u1_id}",
            json={
                "role": "aluno",
                "name": "A",
            },
            headers=headers,
        )
        assert res_short.status_code == 400

        # 4. Permite limpar o telefone enviando string vazia
        res_clear_phone = client.patch(
            f"/api/v1/auth/users/{u1_id}",
            json={
                "role": "aluno",
                "phone": "   ",
            },
            headers=headers,
        )
        assert res_clear_phone.status_code == 200
        assert res_clear_phone.json()["phone"] is None
    finally:
        _delete_user_by_id(u1_id)
        _delete_user_by_id(u2_id)
