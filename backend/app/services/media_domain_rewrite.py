"""
Serviço e middleware de reescrita automática de URLs de mídia para o mesmo domínio.
Quando o aluno acessa a plataforma por um domínio raiz diferente do configurado na CDN
(ex.: domínio .com.br na Hostinger enquanto a CDN aponta para .shop na Cloudflare),
as URLs da CDN são reescritas automaticamente para /cdn-media/... e /cdn-videos/...
no próprio domínio acessado pelo aluno.
"""
import ipaddress
import json
import os
from typing import Any, Optional, Set
from urllib.parse import urlparse

from fastapi import Request
from fastapi.responses import Response

from app.core.config import settings
from app.services.cdn_service import extract_b2_s3_key

VIDEO_EXTENSIONS = {".mp4", ".webm", ".mov", ".mkv"}

MULTI_PART_TLDS = {
    "com.br",
    "net.br",
    "org.br",
    "edu.br",
    "gov.br",
    "art.br",
    "ind.br",
    "co.uk",
    "org.uk",
    "com.au",
    "com.mx",
    "com.ar",
    "com.pt",
}

_EXCLUDED_PATH_PREFIXES = (
    "/api/v1/courses/media-proxy",
    "/api/v1/courses/video-proxy",
    "/api/v1/courses/video-stream-probe",
)

_LOCAL_HOSTS = {"", "localhost", "127.0.0.1", "0.0.0.0", "testserver", "::1"}


def _clean_hostname(raw_host: Optional[str]) -> str:
    if not raw_host or not isinstance(raw_host, str):
        return ""
    candidate = raw_host.split(",", 1)[0].strip().lower()
    if not candidate:
        return ""
    if "://" in candidate:
        candidate = urlparse(candidate).hostname or ""
    else:
        if candidate.startswith("[") and "]" in candidate:
            candidate = candidate[1:candidate.index("]")]
        elif ":" in candidate:
            candidate = candidate.split(":", 1)[0]
    return candidate.strip().rstrip(".")


def _is_ip_address(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        return False


def extract_registrable_domain(host: Optional[str]) -> str:
    """Extrai o domínio registrável (ex.: membros.curso.com.br -> curso.com.br)."""
    clean = _clean_hostname(host)
    if not clean or clean in _LOCAL_HOSTS or _is_ip_address(clean):
        return clean

    parts = [p for p in clean.split(".") if p]
    if len(parts) <= 2:
        return ".".join(parts)

    last_two = ".".join(parts[-2:])
    if last_two in MULTI_PART_TLDS and len(parts) >= 3:
        return ".".join(parts[-3:])
    return last_two


def get_configured_cdn_hosts() -> Set[str]:
    """Retorna os hostnames configurados em BACKBLAZE_CDN_URL e VIDEO_CDN_URL."""
    hosts: Set[str] = set()
    for raw_url in (settings.BACKBLAZE_CDN_URL, settings.VIDEO_CDN_URL):
        val = (raw_url or "").strip()
        if not val or val.startswith("/"):
            continue
        parsed = urlparse(val if "://" in val else f"https://{val}")
        host = _clean_hostname(parsed.netloc or parsed.path)
        if host and host not in _LOCAL_HOSTS and not _is_ip_address(host):
            hosts.add(host)
    return hosts


def get_mismatched_cdn_hosts(
    request_host: Optional[str],
    cdn_hosts: Optional[Set[str]] = None,
) -> Set[str]:
    """
    Retorna os hosts de CDN cujo domínio registrável difere do host da requisição.
    Retorna conjunto vazio se a flag estiver desativada, se o acesso for local
    ou se o domínio da requisição já coincidir com o domínio da CDN.
    """
    if not getattr(settings, "SAME_DOMAIN_MEDIA_PROXY_ENABLED", True):
        return set()

    clean_req = _clean_hostname(request_host)
    if not clean_req or clean_req in _LOCAL_HOSTS or _is_ip_address(clean_req):
        return set()

    req_domain = extract_registrable_domain(clean_req)
    if not req_domain:
        return set()

    hosts = cdn_hosts if cdn_hosts is not None else get_configured_cdn_hosts()
    if not hosts:
        return set()

    return {
        cdn_host
        for cdn_host in hosts
        if extract_registrable_domain(cdn_host) != req_domain
    }


def should_rewrite_media_for_host(
    request_host: Optional[str],
    cdn_hosts: Optional[Set[str]] = None,
) -> bool:
    """Indica se as URLs de mídia devem ser reescritas para o mesmo domínio da requisição."""
    return bool(get_mismatched_cdn_hosts(request_host, cdn_hosts=cdn_hosts))


def rewrite_cdn_url_to_same_domain(url: str, target_cdn_hosts: Set[str]) -> str:
    """Reescreve uma URL absoluta pertencente a `target_cdn_hosts` para /cdn-media/ ou /cdn-videos/."""
    if not url or not isinstance(url, str) or not target_cdn_hosts:
        return url

    trimmed = url.strip()
    if not (trimmed.startswith("http://") or trimmed.startswith("https://")):
        return url

    parsed = urlparse(trimmed)
    url_host = _clean_hostname(parsed.netloc)
    if url_host not in target_cdn_hosts:
        return url

    s3_key = extract_b2_s3_key(trimmed)
    if not s3_key:
        return url

    ext = os.path.splitext(s3_key.split("?", 1)[0].split("#", 1)[0])[1].lower()
    if ext in VIDEO_EXTENSIONS:
        return f"/cdn-videos/{s3_key}"
    return f"/cdn-media/{s3_key}"


def rewrite_media_urls_in_obj(obj: Any, target_cdn_hosts: Set[str]) -> Any:
    """Percorre recursivamente dicts/lists/strings reescrevendo URLs da CDN."""
    if isinstance(obj, str):
        return rewrite_cdn_url_to_same_domain(obj, target_cdn_hosts)
    if isinstance(obj, list):
        return [rewrite_media_urls_in_obj(item, target_cdn_hosts) for item in obj]
    if isinstance(obj, dict):
        return {
            key: rewrite_media_urls_in_obj(value, target_cdn_hosts)
            for key, value in obj.items()
        }
    return obj


def rewrite_media_urls_in_json_bytes(body: bytes, target_cdn_hosts: Set[str]) -> bytes:
    """Reescreve URLs da CDN dentro de um payload JSON em bytes com fast-path."""
    if not body or not target_cdn_hosts:
        return body

    if not any(host.encode("utf-8") in body for host in target_cdn_hosts):
        return body

    try:
        parsed = json.loads(body.decode("utf-8"))
    except Exception:
        return body

    rewritten = rewrite_media_urls_in_obj(parsed, target_cdn_hosts)
    return json.dumps(rewritten, ensure_ascii=False).encode("utf-8")


async def same_domain_media_rewrite_middleware(request: Request, call_next):
    """
    Intercepta respostas JSON de GET quando o aluno acessa por um domínio diferente do da CDN,
    reescrevendo URLs da CDN para /cdn-media/... e /cdn-videos/... no mesmo domínio.
    """
    response = await call_next(request)

    if request.method != "GET" or response.status_code != 200:
        return response

    path = request.url.path or ""
    if any(path.startswith(prefix) for prefix in _EXCLUDED_PATH_PREFIXES):
        return response

    content_type = (response.headers.get("content-type") or "").lower()
    if "application/json" not in content_type and "application/manifest+json" not in content_type:
        return response

    req_host = request.headers.get("x-forwarded-host") or request.headers.get("host") or ""
    mismatched_hosts = get_mismatched_cdn_hosts(req_host)
    if not mismatched_hosts:
        return response

    chunks = []
    async for chunk in response.body_iterator:
        chunks.append(chunk)
    raw_body = b"".join(chunks)

    rewritten_body = rewrite_media_urls_in_json_bytes(raw_body, mismatched_hosts)
    headers = [
        (k, v)
        for k, v in response.raw_headers
        if k.lower() not in (b"content-length", b"transfer-encoding")
    ]
    new_response = Response(
        content=rewritten_body,
        status_code=response.status_code,
        media_type=response.media_type,
    )
    new_response.raw_headers = headers + [
        (b"content-length", str(len(rewritten_body)).encode("ascii"))
    ]
    return new_response
