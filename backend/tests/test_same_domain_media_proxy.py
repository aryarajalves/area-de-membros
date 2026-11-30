import io
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.services import media_domain_rewrite as mdr

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent


def test_extract_registrable_domain():
    assert mdr.extract_registrable_domain("membros.seudominio.com.br") == "seudominio.com.br"
    assert mdr.extract_registrable_domain("aulas-crassos-front.aryaraj.shop:443") == "aryaraj.shop"
    assert mdr.extract_registrable_domain("media.aryaraj.com") == "aryaraj.com"
    assert mdr.extract_registrable_domain("localhost:3010") == "localhost"


def test_mismatched_cdn_hosts_logic(monkeypatch):
    monkeypatch.setattr(settings, "SAME_DOMAIN_MEDIA_PROXY_ENABLED", True)
    cdn_hosts = {"media.aryaraj.shop"}

    # Mesmo domínio raiz (.shop) -> não reescreve (usa Cloudflare direto)
    assert mdr.should_rewrite_media_for_host("aulas-crassos-front.aryaraj.shop", cdn_hosts) is False
    assert mdr.get_mismatched_cdn_hosts("aulas-crassos-front.aryaraj.shop", cdn_hosts) == set()

    # Domínio diferente (.com.br) -> reescreve
    assert mdr.should_rewrite_media_for_host("membros.seudominio.com.br", cdn_hosts) is True
    assert mdr.get_mismatched_cdn_hosts("membros.seudominio.com.br", cdn_hosts) == {"media.aryaraj.shop"}

    # Ambiente local -> não reescreve
    assert mdr.should_rewrite_media_for_host("localhost:3010", cdn_hosts) is False
    assert mdr.should_rewrite_media_for_host("127.0.0.1:8010", cdn_hosts) is False

    # Flag desativada -> não reescreve
    monkeypatch.setattr(settings, "SAME_DOMAIN_MEDIA_PROXY_ENABLED", False)
    assert mdr.should_rewrite_media_for_host("membros.seudominio.com.br", cdn_hosts) is False


def test_rewrite_cdn_url_to_same_domain_and_json_bytes():
    cdn_hosts = {"media.aryaraj.shop"}

    img = "https://media.aryaraj.shop/file/zap-voice/AreaDeMembros/thumbnails/capa_123.webp"
    audio = "https://media.aryaraj.shop/file/zap-voice/AreaDeMembros/chat/voice_99.ogg"
    video = "https://media.aryaraj.shop/file/zap-voice/AreaDeMembros/videos/vid_456.mp4"
    youtube = "https://www.youtube.com/watch?v=abc123"
    traversal = "https://media.aryaraj.shop/file/zap-voice/AreaDeMembros/../segredo.png"

    assert mdr.rewrite_cdn_url_to_same_domain(img, cdn_hosts) == "/cdn-media/AreaDeMembros/thumbnails/capa_123.webp"
    assert mdr.rewrite_cdn_url_to_same_domain(audio, cdn_hosts) == "/cdn-media/AreaDeMembros/chat/voice_99.ogg"
    assert mdr.rewrite_cdn_url_to_same_domain(video, cdn_hosts) == "/cdn-videos/AreaDeMembros/videos/vid_456.mp4"
    assert mdr.rewrite_cdn_url_to_same_domain(youtube, cdn_hosts) == youtube
    assert mdr.rewrite_cdn_url_to_same_domain(traversal, cdn_hosts) == traversal

    payload = (
        '{"cover":"https://media.aryaraj.shop/file/zap-voice/AreaDeMembros/thumbnails/a.png",'
        '"nested":[{"video":"https://media.aryaraj.shop/file/zap-voice/AreaDeMembros/videos/b.mp4"}]}'
    ).encode("utf-8")
    rewritten = mdr.rewrite_media_urls_in_json_bytes(payload, cdn_hosts).decode("utf-8")
    assert '"/cdn-media/AreaDeMembros/thumbnails/a.png"' in rewritten
    assert '"/cdn-videos/AreaDeMembros/videos/b.mp4"' in rewritten


def test_middleware_rewrites_only_on_foreign_domain(monkeypatch):
    monkeypatch.setattr(settings, "SAME_DOMAIN_MEDIA_PROXY_ENABLED", True)
    monkeypatch.setattr(settings, "BACKBLAZE_CDN_URL", "https://media.aryaraj.shop/file/zap-voice")
    monkeypatch.setattr(settings, "VIDEO_CDN_URL", "https://media.aryaraj.shop/file/zap-voice")

    client = TestClient(app)
    fake_wl = {
        "platform_name": "Curso Teste",
        "pwa_app_name": None,
        "login_banner_url": None,
        "logo_url": "https://media.aryaraj.shop/file/zap-voice/AreaDeMembros/thumbnails/logo.webp",
        "pwa_icon_url": "https://media.aryaraj.shop/file/zap-voice/AreaDeMembros/thumbnails/icon.png",
        "logo_size": "medium",
        "bg_color": "#090d16",
        "is_astrology_platform": False,
        "community_feed_students_enabled": False,
        "freelance_enabled": True,
    }

    with patch("app.api.v1.endpoints.whitelabel.get_stored_whitelabel_data", return_value=fake_wl):
        # Acesso pelo domínio .com.br -> reescreve para /cdn-media/
        res_br = client.get(
            "/api/v1/whitelabel/manifest.webmanifest",
            headers={"X-Forwarded-Host": "membros.seudominio.com.br"},
        )
        assert res_br.status_code == 200
        body_br = res_br.json()
        assert body_br["icons"][0]["src"] == "/cdn-media/AreaDeMembros/thumbnails/icon.png"

        # Acesso pelo domínio .shop (mesmo domínio da CDN) -> mantém URL da Cloudflare
        res_shop = client.get(
            "/api/v1/whitelabel/manifest.webmanifest",
            headers={"X-Forwarded-Host": "aulas-crassos-front.aryaraj.shop"},
        )
        assert res_shop.status_code == 200
        body_shop = res_shop.json()
        assert body_shop["icons"][0]["src"] == "https://media.aryaraj.shop/file/zap-voice/AreaDeMembros/thumbnails/icon.png"


def test_media_proxy_endpoint_validation_and_streaming():
    client = TestClient(app)

    # Path fora de AreaDeMembros/ -> 400
    res_bad = client.get("/api/v1/courses/media-proxy/outro/caminho/img.png")
    assert res_bad.status_code == 400

    # Path traversal -> 400
    res_trav = client.get("/api/v1/courses/media-proxy/AreaDeMembros/thumbnails/..%5Csegredo.png")
    assert res_trav.status_code == 400

    # Não encontrado no B2 nem local -> 404
    with patch("app.api.v1.endpoints.media_uploads.fetch_media_object", return_value=None):
        res_404 = client.get("/api/v1/courses/media-proxy/AreaDeMembros/thumbnails/nao_existe_99999.webp")
        assert res_404.status_code == 404

    # Encontrado no B2 -> 200 com Content-Type e Cache-Control
    fake_b2 = {
        "body": io.BytesIO(b"RIFFxxxxWEBPVP8 "),
        "content_type": "application/octet-stream",
        "content_length": 16,
        "content_range": None,
        "accept_ranges": "bytes",
        "status_code": 200,
    }
    with patch("app.api.v1.endpoints.media_uploads.fetch_media_object", return_value=fake_b2):
        res_ok = client.get("/api/v1/courses/media-proxy/AreaDeMembros/thumbnails/capa_teste_ok.webp")
        assert res_ok.status_code == 200
        assert res_ok.content == b"RIFFxxxxWEBPVP8 "
        assert res_ok.headers["content-type"].startswith("image/webp")
        assert "max-age=2592000" in res_ok.headers["cache-control"]


def test_nginx_cdn_media_cache_configured():
    nginx_main_path = REPO_ROOT / "frontend" / "nginx-main.conf"
    if nginx_main_path.exists():
        text = nginx_main_path.read_text(encoding="utf-8")
        assert "proxy_cache_path /var/cache/nginx/media_cache" in text

    nginx_site_path = REPO_ROOT / "frontend" / "nginx.conf"
    if nginx_site_path.exists():
        text = nginx_site_path.read_text(encoding="utf-8")
        assert "location ^~ /cdn-media/" in text
        assert "proxy_cache media_cache;" in text
        assert "/api/v1/courses/media-proxy/$1" in text

        # Garante que `set $backend_upstream` venha antes de `rewrite ... break;`
        # nos dois blocos (/cdn-videos/ e /cdn-media/) para não deixar a variável vazia
        videos_block = text.split("location ^~ /cdn-videos/", 1)[1].split("}", 1)[0]
        media_block = text.split("location ^~ /cdn-media/", 1)[1].split("}", 1)[0]
        assert videos_block.index("set $backend_upstream") < videos_block.index("rewrite ^/cdn-videos/")
        assert media_block.index("set $backend_upstream") < media_block.index("rewrite ^/cdn-media/")
        # Garante que set $backend_upstream vem ANTES de rewrite ... break em /cdn-videos/ e /cdn-media/
        for loc in ("location ^~ /cdn-videos/", "location ^~ /cdn-media/"):
            block = text.split(loc, 1)[1].split("}", 1)[0]
            assert block.index("set $backend_upstream") < block.index("rewrite ")


def test_direct_cdn_videos_and_cdn_media_routes_on_fastapi_app():
    client = TestClient(app)
    fake_video = {
        "body": io.BytesIO(b"\x00\x00\x00\x18ftypmp42"),
        "content_type": "video/mp4",
        "content_length": 12,
        "content_range": "bytes 0-11/12",
        "accept_ranges": "bytes",
        "status_code": 206,
    }
    with patch("app.api.v1.endpoints.media_uploads.fetch_media_object", return_value=fake_video):
        res_vid = client.get(
            "/cdn-videos/AreaDeMembros/videos/vid_direto_ok.mp4",
            headers={"Range": "bytes=0-11"},
        )
        assert res_vid.status_code == 206
        assert res_vid.headers["content-type"].startswith("video/mp4")
        assert res_vid.content == b"\x00\x00\x00\x18ftypmp42"

