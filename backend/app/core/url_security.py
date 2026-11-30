"""
Validador central Anti-SSRF e download seguro de streams remotos.
Bloqueia IPs privados, loopback, link-local (metadados), reservados e hostnames internos.
"""
import ipaddress
import os
import socket
from urllib.parse import urljoin, urlparse
import httpx
from fastapi import HTTPException, status

MAX_REMOTE_VIDEO_BYTES = 2 * 1024 * 1024 * 1024  # 2 GB
_BLOCKED_HOSTNAMES = {"localhost"}
_BLOCKED_SUFFIXES = (".localhost", ".local", ".internal", ".home.arpa")


def _is_blocked_ip(ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    return (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    )


def validate_safe_outbound_url(url: str) -> str:
    """
    Valida se uma URL de saída usa esquema http(s):// e não aponta para
    redes privadas, loopback, metadados de nuvem ou hosts internos.
    """
    if not url or not isinstance(url, str):
        raise ValueError("URL inválida.")

    clean_url = url.strip()
    parsed = urlparse(clean_url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("URL deve utilizar protocolo http:// ou https:// com host válido.")

    hostname = parsed.hostname.strip().lower().rstrip(".")
    if hostname in _BLOCKED_HOSTNAMES or any(hostname.endswith(sfx) for sfx in _BLOCKED_SUFFIXES):
        raise ValueError("URL aponta para host local/interno não permitido.")

    try:
        ip_literal = ipaddress.ip_address(hostname)
    except ValueError:
        ip_literal = None

    if ip_literal is not None:
        if _is_blocked_ip(ip_literal):
            raise ValueError("URL aponta para endereço de rede interno/restrito não permitido.")
        return clean_url

    if "." not in hostname:
        raise ValueError("URL aponta para hostname interno não permitido.")

    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    try:
        addr_info = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
    except socket.gaierror:
        return clean_url

    for item in addr_info:
        ip_str = item[4][0]
        try:
            resolved_ip = ipaddress.ip_address(ip_str.split("%")[0])
        except ValueError:
            continue
        if _is_blocked_ip(resolved_ip):
            raise ValueError("URL resolve para endereço de rede interno/restrito não permitido.")

    return clean_url


async def download_remote_stream_safely(
    url: str,
    dest_path: str,
    max_bytes: int = MAX_REMOTE_VIDEO_BYTES,
    max_redirects: int = 3,
) -> None:
    """
    Baixa um arquivo remoto via streaming validando cada salto contra SSRF
    e impondo teto rígido de bytes gravados.
    """
    current_url = validate_safe_outbound_url(url)

    async with httpx.AsyncClient(timeout=300.0, follow_redirects=False) as client:
        for _ in range(max_redirects + 1):
            current_url = validate_safe_outbound_url(current_url)
            async with client.stream("GET", current_url) as response:
                if response.status_code in (301, 302, 303, 307, 308):
                    location = response.headers.get("location")
                    if not location:
                        raise HTTPException(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            detail="Redirecionamento inválido na URL do vídeo.",
                        )
                    current_url = urljoin(current_url, location)
                    continue

                if response.status_code != 200:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Não foi possível acessar o arquivo de vídeo remoto (HTTP {response.status_code}).",
                    )

                content_length = response.headers.get("content-length")
                if content_length and content_length.isdigit() and int(content_length) > max_bytes:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="O vídeo remoto excede o limite máximo permitido.",
                    )

                total_bytes = 0
                try:
                    with open(dest_path, "wb") as f:
                        async for chunk in response.aiter_bytes(chunk_size=65536):
                            total_bytes += len(chunk)
                            if total_bytes > max_bytes:
                                raise HTTPException(
                                    status_code=status.HTTP_400_BAD_REQUEST,
                                    detail="O vídeo remoto excede o limite máximo permitido.",
                                )
                            f.write(chunk)
                except Exception:
                    if os.path.exists(dest_path):
                        os.remove(dest_path)
                    raise
                return

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Excesso de redirecionamentos na URL do vídeo.",
    )
