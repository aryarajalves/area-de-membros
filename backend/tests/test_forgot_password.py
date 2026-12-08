from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.core.database import Base
from app.core.security import get_password_hash
from app.main import app
from app.models.user import PasswordResetToken, User
from tests.conftest import TestingSessionLocal, engine

client = TestClient(app)


def test_forgot_password_sends_email_for_active_user():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        user = db.query(User).filter(User.email == "forgot_test@example.com").first()
        if not user:
            user = User(
                email="forgot_test@example.com",
                name="Aluno Forgot",
                hashed_password=get_password_hash("Secret123!"),
                role="user",
                is_active=True,
                token_version=1,
            )
            db.add(user)
            db.commit()
            db.refresh(user)
        user_id = user.id
    finally:
        db.close()

    mock_send = AsyncMock(return_value=True)
    with patch("app.services.email.send_password_reset_email", mock_send):
        res = client.post(
            "/api/v1/auth/forgot-password",
            json={"email": "forgot_test@example.com"},
        )

    assert res.status_code == 200
    assert "Se o e-mail estiver cadastrado" in res.json()["message"]
    mock_send.assert_awaited_once()
    assert "/reset-password?token=" in mock_send.call_args.kwargs["reset_url"]

    db = TestingSessionLocal()
    try:
        token_row = (
            db.query(PasswordResetToken)
            .filter(PasswordResetToken.user_id == user_id)
            .order_by(PasswordResetToken.id.desc())
            .first()
        )
        assert token_row is not None
        assert token_row.is_used is False
        exp = token_row.expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        diff_minutes = (exp - datetime.now(timezone.utc)).total_seconds() / 60
        assert 25 <= diff_minutes <= 31
    finally:
        db.close()


def test_forgot_password_unknown_email_returns_generic_success():
    mock_send = AsyncMock(return_value=True)
    with patch("app.services.email.send_password_reset_email", mock_send):
        res = client.post(
            "/api/v1/auth/forgot-password",
            json={"email": "nao_existe_999@example.com"},
        )

    assert res.status_code == 200
    assert "Se o e-mail estiver cadastrado" in res.json()["message"]
    mock_send.assert_not_awaited()
