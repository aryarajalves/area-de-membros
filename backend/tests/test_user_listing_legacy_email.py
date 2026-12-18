"""Teste de regressão: listagem de usuários não deve falhar com 500 ao ler e-mail legado (.local)."""

import uuid
from fastapi.testclient import TestClient

from app.core.database import Base
from app.core.security import create_access_token, get_password_hash
from app.main import app
from app.models.user import User
from tests.conftest import TestingSessionLocal, engine

client = TestClient(app)


def test_list_users_does_not_fail_on_special_use_domain_email():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        admin = User(
            email=f"admin_{uuid.uuid4().hex[:8]}@example.com",
            name="Admin Listagem",
            hashed_password=get_password_hash("SenhaForte123!"),
            role="admin",
            is_active=True,
            token_version=1,
        )
        legacy_user = User(
            email=f"legacy_{uuid.uuid4().hex[:8]}@teste.local",
            name="Usuário Legado Local",
            hashed_password=get_password_hash("SenhaForte123!"),
            role="aluno",
            is_active=True,
            token_version=1,
        )
        db.add_all([admin, legacy_user])
        db.commit()

        token = create_access_token(data={"sub": str(admin.id), "token_version": 1})
        res = client.get(
            f"/api/v1/auth/users?search={legacy_user.name}",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert res.status_code == 200
        emails = [u["email"] for u in res.json()["items"]]
        assert legacy_user.email in emails
    finally:
        db.close()
