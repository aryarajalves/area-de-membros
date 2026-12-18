import base64
import ipaddress
import os
import uuid
from pathlib import Path
from typing import Dict, Optional
from urllib.parse import urlparse

from fastapi import HTTPException, UploadFile, status

from app.core.file_validation import read_upload_with_limit, validate_file_magic_bytes
from app.core.logger import logger
from app.services.storage import upload_media_file

BASE_UPLOAD_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "uploads",
)
TUTOR_MEDIA_DIR = os.path.join(BASE_UPLOAD_DIR, "tutor_ia")
os.makedirs(TUTOR_MEDIA_DIR, exist_ok=True)

ALLOWED_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
MAX_TUTOR_IMAGE_BYTES = 8 * 1024 * 1024  # 8 MB

EXT_TO_MIME = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".gif": "image/gif",
}


async def process_tutor_image_upload(file: UploadFile) -> Dict[str, str]:
    """Valida e salva imagem/print enviada ao Tutor IA (somente imagens até 8 MB)."""
    filename = file.filename or "print.png"
    ext = os.path.splitext(filename)[1].lower()

    if ext not in ALLOWED_IMAGE_EXTS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Formato não permitido. Envie apenas imagens (JPG, PNG, WEBP ou GIF).",
        )

    content = await read_upload_with_limit(file, MAX_TUTOR_IMAGE_BYTES, "8 MB")
    validate_file_magic_bytes(content, filename)

    mime_type = EXT_TO_MIME.get(ext, "image/png")
    unique_name = f"tutor_{uuid.uuid4().hex[:14]}{ext}"

    b2_url = upload_media_file(
        file_bytes=content,
        filename=unique_name,
        content_type=mime_type,
        folder="AreaDeMembros/tutor_ia/",
    )
    if b2_url:
        logger.info(f"[TUTOR IA MEDIA] Imagem salva no B2: {unique_name}")
        return {"image_url": b2_url}

    target_path = os.path.join(TUTOR_MEDIA_DIR, unique_name)
    with open(target_path, "wb") as f:
        f.write(content)

    logger.info(f"[TUTOR IA MEDIA] Imagem salva localmente: {unique_name}")
    return {"image_url": f"/uploads/tutor_ia/{unique_name}"}


def _validate_public_https_url(raw_url: str) -> str:
    """Valida URL HTTPS pública para evitar SSRF com IPs internos/loopback/metadata."""
    parsed = urlparse(raw_url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="URL de imagem inválida.",
        )

    hostname = parsed.hostname.lower()
    if hostname in {"localhost", "127.0.0.1", "0.0.0.0", "::1", "169.254.169.254"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="URL de imagem não permitida.",
        )

    try:
        ip_obj = ipaddress.ip_address(hostname)
        if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_reserved:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="URL de imagem não permitida.",
            )
    except ValueError:
        pass

    return raw_url


def resolve_tutor_image_for_llm(image_url: Optional[str]) -> Optional[str]:
    """
    Converte uma URL de imagem local (`/uploads/tutor_ia/...`) em data URL base64
    para o modelo de IA enxergar mesmo em ambiente local, ou valida URL HTTPS pública.
    """
    if not image_url or not image_url.strip():
        return None

    clean_url = image_url.strip()
    if clean_url.startswith("/uploads/tutor_ia/"):
        rel_name = clean_url.replace("/uploads/tutor_ia/", "", 1)
        if not rel_name or "/" in rel_name or "\\" in rel_name or ".." in rel_name:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Caminho de imagem inválido.",
            )

        base_dir = Path(TUTOR_MEDIA_DIR).resolve()
        target_file = (base_dir / rel_name).resolve()
        if target_file.parent != base_dir or not target_file.exists() or not target_file.is_file():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Imagem não encontrada no servidor.",
            )

        ext = target_file.suffix.lower()
        mime_type = EXT_TO_MIME.get(ext, "image/png")
        encoded = base64.b64encode(target_file.read_bytes()).decode("ascii")
        return f"data:{mime_type};base64,{encoded}"

    if clean_url.startswith("https://"):
        return _validate_public_https_url(clean_url)

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Formato de URL de imagem não suportado.",
    )
