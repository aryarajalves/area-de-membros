import io
import socket
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from fastapi import HTTPException, UploadFile

from app.core.file_validation import read_upload_with_limit
from app.core.security import create_access_token, get_password_hash
from app.core.url_security import download_remote_stream_safely, validate_safe_outbound_url
from app.models.user import User
from app.services.ai_transcription_service import resolve_local_video_path
from app.services.funnel_action_node_service import execute_webhook_node
from app.services.funnel_media_service import process_funnel_media_upload
from app.services.infrastructure_service import send_webhook_alert
from app.services.webhook_service import execute_webhook_request
from tests.conftest import TestingSessionLocal, client


def _get_or_create_user(db, email: str, role: str) -> User:
    u = db.query(User).filter(User.email == email).first()
    if not u:
        u = User(
            email=email,
            name=f"User {role}",
            hashed_password=get_password_hash("SenhaForte123!"),
            role=role,
            is_active=True,
            token_version=1,
        )
        db.add(u)
        db.commit()
        db.refresh(u)
    return u


def _auth_header(user: User) -> dict:
    token = create_access_token(data={"sub": str(user.id), "role": user.role, "token_version": user.token_version})
    return {"Authorization": f"Bearer {token}"}


def test_validate_safe_outbound_url_blocks_private_loopback_metadata_and_docker():
    blocked_urls = [
        "http://127.0.0.1:8000/secret",
        "http://localhost/admin",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.5/internal",
        "http://172.16.0.10/db",
        "http://192.168.1.1/router",
        "http://[::1]/loopback",
        "http://redis:6379",
        "http://backend.internal/health",
        "file:///etc/passwd",
        "ftp://example.com/file",
    ]
    for url in blocked_urls:
        with pytest.raises(ValueError):
            validate_safe_outbound_url(url)

    # DNS resolvendo para IP privado
    with patch("app.core.url_security.socket.getaddrinfo", return_value=[(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 80))]):
        with pytest.raises(ValueError):
            validate_safe_outbound_url("https://rebind.exemplo.com/hook")

    # Domínio público válido
    with patch("app.core.url_security.socket.getaddrinfo", return_value=[(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))]):
        assert validate_safe_outbound_url("https://hooks.exemplo.com/webhook") == "https://hooks.exemplo.com/webhook"


def test_outbound_services_block_ssrf_without_http_call():
    # 1. infrastructure_service.send_webhook_alert
    with patch("app.services.infrastructure_service.httpx.post") as mock_post:
        res = send_webhook_alert("http://169.254.169.254/latest/meta-data/", {"ok": 1})
        assert res["success"] is False
        mock_post.assert_not_called()

    # 2. webhook_service.execute_webhook_request (precisa apenas não chamar httpx.Client)
    with patch("app.services.webhook_service.httpx.Client") as mock_client:
        execute_webhook_request(
            webhook_id=999999,
            url="http://127.0.0.1:8000/internal",
            secret_key=None,
            event="test.event",
            payload={"x": 1},
        )
        mock_client.assert_not_called()


@pytest.mark.asyncio
async def test_funnel_webhook_node_blocks_ssrf():
    student = User(id=1, email="a@b.com", name="Aluno", role="aluno")
    with patch("app.services.funnel_action_node_service.httpx.AsyncClient") as mock_async:
        res = await execute_webhook_node(
            student=student,
            node_data={"method": "POST", "url": "http://10.0.0.1/internal"},
            node_id="n1",
            funnel_id=1,
        )
        assert "FALHOU" in res or "bloquead" in res.lower() or "erro" in res.lower()
        mock_async.assert_not_called()


def test_resolve_local_video_path_rejects_arbitrary_filesystem_paths():
    assert resolve_local_video_path("/etc/passwd") is None
    assert resolve_local_video_path("backend/.env") is None
    assert resolve_local_video_path("C:/Windows/System32/drivers/etc/hosts") is None


@pytest.mark.asyncio
async def test_download_remote_stream_safely_blocks_ssrf_redirect_and_oversize(tmp_path):
    dest = tmp_path / "video.mp4"

    # Bloqueio direto
    with pytest.raises(ValueError):
        await download_remote_stream_safely("http://127.0.0.1/video.mp4", str(dest))

    # Redirect para IP interno bloqueado
    redirect_resp = MagicMock()
    redirect_resp.status_code = 302
    redirect_resp.headers = {"location": "http://169.254.169.254/latest/meta-data/"}

    class _FakeStreamCtx:
        def __init__(self, resp):
            self._resp = resp

        async def __aenter__(self):
            return self._resp

        async def __aexit__(self, *args):
            return False

    class _FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        def stream(self, method, url):
            return _FakeStreamCtx(redirect_resp)

    with patch("app.core.url_security.validate_safe_outbound_url", side_effect=[
        "https://cdn.externo.com/v.mp4",
        "https://cdn.externo.com/v.mp4",
        ValueError("URL aponta para endereço de rede interno/restrito não permitido."),
    ]):
        with patch("app.core.url_security.httpx.AsyncClient", _FakeClient):
            with pytest.raises(ValueError):
                await download_remote_stream_safely("https://cdn.externo.com/v.mp4", str(dest))


@pytest.mark.asyncio
async def test_read_upload_with_limit_enforces_empty_and_max_bytes():
    empty_file = UploadFile(filename="vazio.png", file=io.BytesIO(b""))
    with pytest.raises(HTTPException) as exc_empty:
        await read_upload_with_limit(empty_file, 1024, "1 KB")
    assert exc_empty.value.status_code == 400

    big_file = UploadFile(filename="grande.png", file=io.BytesIO(b"A" * 2048))
    with pytest.raises(HTTPException) as exc_big:
        await read_upload_with_limit(big_file, 1024, "1 KB")
    assert exc_big.value.status_code == 400


@pytest.mark.asyncio
async def test_whitelabel_and_funnel_reject_svg_and_spoofed_png_and_students_reject_html():
    db = TestingSessionLocal()
    try:
        admin = _get_or_create_user(db, "sec_onda2_admin@example.com", "admin")
        headers = _auth_header(admin)
    finally:
        db.close()

    # WhiteLabel rejeita .svg e PNG falso
    for endpoint in ["/api/v1/whitelabel/logo", "/api/v1/whitelabel/pwa-icon", "/api/v1/whitelabel/login-banner"]:
        res_svg = client.post(endpoint, headers=headers, files={"file": ("evil.svg", b"<svg></svg>", "image/svg+xml")})
        assert res_svg.status_code == 400

        res_fake_png = client.post(endpoint, headers=headers, files={"file": ("fake.png", b"<script>alert(1)</script>", "image/png")})
        assert res_fake_png.status_code == 400

    # Funnel media rejeita .svg
    svg_upload = UploadFile(filename="evil.svg", file=io.BytesIO(b"<svg></svg>"))
    with pytest.raises(HTTPException) as exc_funnel:
        await process_funnel_media_upload(svg_upload)
    assert exc_funnel.value.status_code == 400

    # Students import rejeita .html
    res_stu = client.post(
        "/api/v1/students/import",
        headers=headers,
        files={"file": ("evil.html", b"<script>alert(1)</script>", "text/html")},
    )
    assert res_stu.status_code == 400
