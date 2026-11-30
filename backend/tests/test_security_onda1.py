import io
import os
import json
from unittest.mock import AsyncMock, MagicMock, patch

from app.core.ai_security import (
    TUTOR_MAX_TOKENS,
    acquire_tutor_generation_lock,
    clear_all_tutor_locks,
    release_tutor_generation_lock,
)
from app.core.security import create_access_token, get_password_hash
from app.models.course import Course, Lesson, LessonAttachment, Module, UserCourse
from app.models.tutor_ia import AiTutorSetting
from app.models.user import User
from app.services.introduction_media_service import parse_video_embed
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


def test_path_traversal_blocked_on_public_media_routes():
    for url in [
        "/api/v1/community/stories/media/..%2F..%2F.env",
        "/api/v1/support/files/..%2F..%2F.env",
        "/api/v1/introductions/media/..%2F..%2F.env",
        "/api/v1/community/feed/media/..%2F..%2F.env",
        "/api/v1/chat/media/..%2F..%2F.env",
        "/api/v1/auth/avatars/..%2F..%2F.env",
        "/api/v1/courses/attachments/..%2F..%2F.env",
    ]:
        res = client.get(url)
        assert res.status_code in (400, 404), f"Esperado 400/404 em {url}, veio {res.status_code}"


def test_upload_comment_audio_blocks_svg_html_spoof_and_accepts_valid_ogg():
    db = TestingSessionLocal()
    try:
        manager = _get_or_create_user(db, "sec_audio_manager@example.com", "admin")
        headers = _auth_header(manager)
    finally:
        db.close()

    # Tentativa de bypass enviando .svg com Content-Type audio/mpeg
    res_svg = client.post(
        "/api/v1/community/feed/comments/upload-audio",
        headers=headers,
        files={"file": ("evil.svg", b"<svg onload=alert(1)>", "audio/mpeg")},
    )
    assert res_svg.status_code == 400

    # Tentativa de bypass enviando .html com Content-Type audio/webm
    res_html = client.post(
        "/api/v1/community/feed/comments/upload-audio",
        headers=headers,
        files={"file": ("evil.html", b"<script>alert(1)</script>", "audio/webm")},
    )
    assert res_html.status_code == 400

    # Extensão válida .ogg, mas magic bytes falsos
    res_fake_bytes = client.post(
        "/api/v1/community/feed/comments/upload-audio",
        headers=headers,
        files={"file": ("fake.ogg", b"<script>alert(1)</script>", "audio/ogg")},
    )
    assert res_fake_bytes.status_code == 400

    # Áudio OGG válido com magic bytes OggS
    res_ok = client.post(
        "/api/v1/community/feed/comments/upload-audio",
        headers=headers,
        files={"file": ("voice.ogg", b"OggS\x00\x02\x00\x00" + b"\x00" * 32, "audio/ogg")},
    )
    assert res_ok.status_code == 200
    assert res_ok.json()["audio_url"].endswith(".ogg")


def test_upload_tutorial_video_blocks_invalid_extension_and_magic_bytes():
    db = TestingSessionLocal()
    try:
        admin = _get_or_create_user(db, "sec_tut_admin@example.com", "admin")
        headers = _auth_header(admin)
    finally:
        db.close()

    res_html = client.post(
        "/api/v1/tutorials/upload-video",
        headers=headers,
        files={"file": ("payload.html", b"<script>alert(1)</script>", "text/html")},
    )
    assert res_html.status_code == 400

    res_bad_mp4 = client.post(
        "/api/v1/tutorials/upload-video",
        headers=headers,
        files={"file": ("fake.mp4", b"not-a-video-payload", "video/mp4")},
    )
    assert res_bad_mp4.status_code == 400


def test_html_attachment_and_feed_svg_headers():
    from app.api.v1.endpoints.media_uploads import ATTACHMENTS_DIR
    from app.api.v1.endpoints.community_feed import COMMUNITY_UPLOAD_DIR

    os.makedirs(ATTACHMENTS_DIR, exist_ok=True)
    os.makedirs(COMMUNITY_UPLOAD_DIR, exist_ok=True)

    html_name = "test_mindmap_sec.html"
    svg_name = "test_legacy_sec.svg"
    html_path = os.path.join(ATTACHMENTS_DIR, html_name)
    svg_path = os.path.join(COMMUNITY_UPLOAD_DIR, svg_name)

    with open(html_path, "w", encoding="utf-8") as f:
        f.write("<html><body>Mapa</body></html>")
    with open(svg_path, "w", encoding="utf-8") as f:
        f.write("<svg></svg>")

    try:
        res_html = client.get(f"/api/v1/courses/attachments/{html_name}")
        assert res_html.status_code == 200
        assert res_html.headers.get("content-security-policy") == "sandbox allow-scripts"
        assert res_html.headers.get("x-content-type-options") == "nosniff"

        res_svg = client.get(f"/api/v1/community/feed/media/{svg_name}")
        assert res_svg.status_code == 200
        assert "svg" not in res_svg.headers.get("content-type", "")
        assert res_svg.headers.get("content-disposition", "").startswith("attachment")
        assert res_svg.headers.get("x-content-type-options") == "nosniff"
    finally:
        if os.path.exists(html_path):
            os.remove(html_path)
        if os.path.exists(svg_path):
            os.remove(svg_path)


def test_tutor_ia_idor_enrollment_lesson_ownership_max_tokens_and_lock():
    clear_all_tutor_locks()
    db = TestingSessionLocal()
    try:
        student = _get_or_create_user(db, "sec_tutor_student@example.com", "aluno")
        headers = _auth_header(student)

        setting = db.query(AiTutorSetting).first()
        if not setting:
            setting = AiTutorSetting(is_enabled=True, access_mode="public", default_monthly_free_questions=10)
            db.add(setting)
        else:
            setting.is_enabled = True
            setting.access_mode = "public"
        db.commit()

        course_owned = Course(title="Curso Matriculado Sec", is_published=True)
        course_paid = Course(title="Curso Fechado Sec", is_published=True)
        db.add_all([course_owned, course_paid])
        db.commit()
        db.refresh(course_owned)
        db.refresh(course_paid)

        mod_paid = Module(course_id=course_paid.id, title="Mod Pago", order_index=1)
        db.add(mod_paid)
        db.commit()
        db.refresh(mod_paid)

        lesson_paid = Lesson(module_id=mod_paid.id, title="Aula Paga", order_index=1)
        db.add(lesson_paid)
        db.commit()
        db.refresh(lesson_paid)

        if not db.query(UserCourse).filter(UserCourse.user_id == student.id, UserCourse.course_id == course_owned.id).first():
            db.add(UserCourse(user_id=student.id, course_id=course_owned.id))
            db.commit()

        owned_id = course_owned.id
        paid_id = course_paid.id
        paid_lesson_id = lesson_paid.id
        student_id = student.id
    finally:
        db.close()

    # 1. Aluno sem matrícula no course_paid -> 403
    res_idor = client.post(
        "/api/v1/tutor-ia/chat",
        headers=headers,
        json={"course_id": paid_id, "message": "Me dê o conteúdo pago"},
    )
    assert res_idor.status_code == 403

    # 2. Aluno matriculado em course_owned tentando acessar lesson_id de course_paid -> 403
    res_cross_lesson = client.post(
        "/api/v1/tutor-ia/chat",
        headers=headers,
        json={"course_id": owned_id, "lesson_id": paid_lesson_id, "message": "Resumo da aula paga"},
    )
    assert res_cross_lesson.status_code == 403

    # 3. Lock de concorrência ativo -> 429
    assert acquire_tutor_generation_lock(student_id) is True
    try:
        res_locked = client.post(
            "/api/v1/tutor-ia/chat",
            headers=headers,
            json={"course_id": owned_id, "message": "Requisição simultânea"},
        )
        assert res_locked.status_code == 429
    finally:
        release_tutor_generation_lock(student_id)

    # 4. Chamada válida inclui max_tokens no payload da OpenAI
    captured_payloads = []
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json = lambda: {
        "choices": [{"message": {"content": "Resposta segura"}}],
        "usage": {"prompt_tokens": 10, "completion_tokens": 5},
    }

    async def fake_post(self, url, **kwargs):
        captured_payloads.append(kwargs.get("json"))
        return mock_resp

    with patch("httpx.AsyncClient.post", new=fake_post):
        with patch("app.services.ai_tutor_service.get_openai_api_key", return_value="sk-test"):
            res_ok = client.post(
                "/api/v1/tutor-ia/chat",
                headers=headers,
                json={"course_id": owned_id, "message": "Dúvida legítima no curso"},
            )
    assert res_ok.status_code == 200
    chat_payloads = [p for p in captured_payloads if isinstance(p, dict) and "messages" in p]
    assert len(chat_payloads) == 1
    assert chat_payloads[0]["max_tokens"] == TUTOR_MAX_TOKENS


def test_parse_video_embed_blocks_javascript_scheme():
    assert parse_video_embed("javascript:alert(1)") == (None, None)
    assert parse_video_embed("data:text/html,<script>alert(1)</script>") == (None, None)
    url, provider = parse_video_embed("https://www.youtube.com/watch?v=dQw4w9WgXcQ")
    assert provider == "youtube"
    assert url == "https://www.youtube.com/embed/dQw4w9WgXcQ"
