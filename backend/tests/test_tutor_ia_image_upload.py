import io
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.models.course import Course, UserCourse
from app.models.tutor_ia import AiTutorMessage
from app.models.user import User
from app.services.tutor_media_service import resolve_tutor_image_for_llm
from tests.conftest import TestingSessionLocal

client = TestClient(app)

VALID_PNG_BYTES = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15c\x89"


def _get_superadmin_headers():
    res = client.post(
        "/api/v1/auth/login",
        json={"email": settings.SUPERADMIN_EMAIL, "password": settings.SUPERADMIN_PASSWORD},
    )
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_tutor_upload_image_success_and_reject_non_images():
    headers = _get_superadmin_headers()

    with patch("app.services.tutor_media_service.upload_media_file", return_value=None):
        res_ok = client.post(
            "/api/v1/tutor-ia/upload-image",
            files={"file": ("print.png", io.BytesIO(VALID_PNG_BYTES), "image/png")},
            headers=headers,
        )
    assert res_ok.status_code == 200
    data_ok = res_ok.json()
    assert data_ok["image_url"].startswith("/uploads/tutor_ia/tutor_")
    assert data_ok["image_url"].endswith(".png")

    # Rejeita PDF, áudio e SVG
    for fname, content, mime in [
        ("doc.pdf", b"%PDF-1.4\n...", "application/pdf"),
        ("audio.mp3", b"ID3\x03\x00", "audio/mpeg"),
        ("vet.svg", b"<svg></svg>", "image/svg+xml"),
    ]:
        res_bad = client.post(
            "/api/v1/tutor-ia/upload-image",
            files={"file": (fname, io.BytesIO(content), mime)},
            headers=headers,
        )
        assert res_bad.status_code == 400

    # Rejeita extensão .png com magic bytes falsos
    res_fake = client.post(
        "/api/v1/tutor-ia/upload-image",
        files={"file": ("fake.png", io.BytesIO(b"not-a-real-png"), "image/png")},
        headers=headers,
    )
    assert res_fake.status_code == 400


def test_resolve_tutor_image_for_llm_security_and_base64():
    headers = _get_superadmin_headers()
    with patch("app.services.tutor_media_service.upload_media_file", return_value=None):
        res_ok = client.post(
            "/api/v1/tutor-ia/upload-image",
            files={"file": ("mapa.png", io.BytesIO(VALID_PNG_BYTES), "image/png")},
            headers=headers,
        )
    local_url = res_ok.json()["image_url"]

    resolved = resolve_tutor_image_for_llm(local_url)
    assert resolved.startswith("data:image/png;base64,")

    # Bloqueia Path Traversal e SSRF
    for bad_url in [
        "/uploads/tutor_ia/../../etc/passwd",
        "http://localhost:8000/secret.png",
        "https://127.0.0.1/secret.png",
        "https://169.254.169.254/latest/meta-data",
    ]:
        with pytest.raises(HTTPException) as exc:
            resolve_tutor_image_for_llm(bad_url)
        assert exc.value.status_code == 400


def test_tutor_chat_with_image_persists_and_returns_in_history():
    headers = _get_superadmin_headers()
    db = TestingSessionLocal()
    try:
        admin = db.query(User).filter(User.email == settings.SUPERADMIN_EMAIL).first()
        course = Course(title="Curso Teste Imagem Tutor", description="Desc")
        db.add(course)
        db.commit()
        db.refresh(course)
        db.add(UserCourse(user_id=admin.id, course_id=course.id, access_duration="lifetime"))
        db.commit()
        course_id = course.id
    finally:
        db.close()

    with patch("app.services.tutor_media_service.upload_media_file", return_value=None):
        up = client.post(
            "/api/v1/tutor-ia/upload-image",
            files={"file": ("duvida.png", io.BytesIO(VALID_PNG_BYTES), "image/png")},
            headers=headers,
        )
    uploaded_url = up.json()["image_url"]

    fake_resp = MagicMock()
    fake_resp.status_code = 200
    fake_resp.json.return_value = {
        "choices": [{"message": {"content": "Analisei a imagem enviada com sucesso."}}],
        "usage": {"prompt_tokens": 120, "completion_tokens": 20},
    }

    with patch("app.services.ai_tutor_service.httpx.AsyncClient") as mock_client_cls:
        mock_instance = AsyncMock()
        mock_instance.post = AsyncMock(return_value=fake_resp)
        mock_client_cls.return_value.__aenter__.return_value = mock_instance

        chat_res = client.post(
            "/api/v1/tutor-ia/chat",
            json={"course_id": course_id, "message": "", "image_url": uploaded_url},
            headers=headers,
        )
        assert chat_res.status_code == 200
        assert "Analisei a imagem" in chat_res.json()["reply"]

        # Confirma que o payload enviado à OpenAI incluiu image_url multimodal
        sent_payload = mock_instance.post.call_args.kwargs["json"]
        last_msg_content = sent_payload["messages"][-1]["content"]
        assert isinstance(last_msg_content, list)
        assert last_msg_content[1]["type"] == "image_url"
        assert last_msg_content[1]["image_url"]["url"].startswith("data:image/png;base64,")

    hist_res = client.get(f"/api/v1/tutor-ia/history?course_id={course_id}", headers=headers)
    assert hist_res.status_code == 200
    user_msgs = [m for m in hist_res.json() if m["role"] == "user"]
    assert any(m["image_url"] == uploaded_url for m in user_msgs)

    db = TestingSessionLocal()
    try:
        db.query(AiTutorMessage).filter(AiTutorMessage.course_id == course_id).delete()
        db.query(UserCourse).filter(UserCourse.course_id == course_id).delete()
        db.query(Course).filter(Course.id == course_id).delete()
        db.commit()
    finally:
        db.close()
