"""
Endpoints de Upload e Streaming de Mídias (Vídeos, Capas e Anexos) com suporte a Presigned URL para o Backblaze B2.
"""
import mimetypes
import os
import uuid
import threading
from pydantic import BaseModel
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status, UploadFile, File
from fastapi.responses import FileResponse, StreamingResponse
from app.models.user import User
from app.schemas.course import VideoUploadUrlRequest, VideoUploadUrlResponse
from app.api.v1.endpoints.users import require_admin_or_superadmin
from app.core.file_validation import read_upload_with_limit, validate_file_magic_bytes
from app.core.logger import logger
from app.core.path_security import HTML_SANDBOX_CSP, SAFE_FILE_HEADERS, safe_resolve_file
from app.services.cdn_service import extract_b2_s3_key, build_same_domain_proxy_url
from app.services.image_optimizer import optimize_image
from app.services.video_optimizer import (
    optimize_video_bytes,
    trigger_background_video_optimization,
    run_pending_media_optimizations,
    get_video_optimization_info
)
from app.services.storage import (
    upload_media_file,
    delete_media_file,
    generate_presigned_upload_url,
    fetch_media_object,
    head_media_object,
    VIDEO_PROXY_MAX_RANGE_CHUNK_BYTES,
)


class OptimizeVideoPayload(BaseModel):
    video_url: str

router = APIRouter(prefix="/courses", tags=["Mídias e Conteúdos"])

BASE_UPLOAD_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))),
    "uploads"
)
THUMBNAILS_DIR = os.path.join(BASE_UPLOAD_DIR, "thumbnails")
VIDEOS_DIR = os.path.join(BASE_UPLOAD_DIR, "videos")
ATTACHMENTS_DIR = os.path.join(BASE_UPLOAD_DIR, "attachments")

os.makedirs(THUMBNAILS_DIR, exist_ok=True)
os.makedirs(VIDEOS_DIR, exist_ok=True)
os.makedirs(ATTACHMENTS_DIR, exist_ok=True)


@router.post(
    "/generate-video-upload-url",
    response_model=VideoUploadUrlResponse,
    tags=["Aulas e Conteúdos"],
    summary="Gerar URL Pré-Assinada de Upload de Vídeo",
    description="Gera URL pré-assinada temporária para upload direto do navegador ao Backblaze B2 sem passar pela VPS."
)
def create_video_presigned_url(
    payload: VideoUploadUrlRequest,
    current_user: User = Depends(require_admin_or_superadmin)
):
    """
    Gera uma URL pré-assinada segura para upload direto do navegador ao Backblaze B2.
    Se o Backblaze B2 não estiver configurado (ex: dev local sem credenciais),
    retorna direct_upload=False indicando que o frontend deve usar o endpoint local /upload-video.
    """
    allowed_extensions = {".mp4", ".webm", ".mov", ".mkv"}
    filename = payload.filename or ""
    ext = os.path.splitext(filename)[1].lower()

    if ext not in allowed_extensions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Formato de vídeo inválido. Utilize MP4, WebM, MOV ou MKV."
        )

    unique_name = f"vid_{uuid.uuid4().hex[:14]}{ext}"
    video_content_type_map = {
        ".mp4": "video/mp4",
        ".webm": "video/webm",
        ".mov": "video/quicktime",
        ".mkv": "video/x-matroska"
    }
    content_type = payload.content_type or video_content_type_map.get(ext, "video/mp4")

    # 1. Tentar gerar presigned URL direta do Backblaze B2
    presigned = generate_presigned_upload_url(
        filename=unique_name,
        content_type=content_type,
        folder="AreaDeMembros/videos/"
    )

    if presigned:
        return {
            "direct_upload": True,
            "upload_url": presigned["upload_url"],
            "video_url": presigned["video_url"],
            "final_url": presigned["video_url"],
            "method": "PUT"
        }

    # 2. Fallback para upload tradicional no backend local se Backblaze B2 não estiver ativo
    logger.warning(
        f"[Upload de Vídeo] Backblaze B2 não está totalmente configurado para presigned upload do arquivo '{filename}'. "
        f"Realizando fallback para upload local em /upload-video. "
        f"Para habilitar upload direto de grandes arquivos, verifique BACKBLAZE_CDN_URL / BACKBLAZE_ENDPOINT_URL e chaves B2."
    )
    return {
        "direct_upload": False,
        "upload_url": "/api/v1/courses/upload-video",
        "video_url": None,
        "final_url": None,
        "method": "POST"
    }


@router.post(
    "/upload-thumbnail",
    tags=["Cursos e Módulos"],
    summary="Upload de Capa/Thumbnail do Curso",
    description="Envia imagem de capa do curso (JPG, PNG, WEBP até 5 MB) com upload para Backblaze B2 ou armazenamento local."
)
async def upload_thumbnail(
    file: UploadFile = File(...),
    current_user: User = Depends(require_admin_or_superadmin)
):
    """
    Faz upload de imagem de thumbnail para o Backblaze B2 (ou fallback local).
    Tamanho recomendado: 1280x720 pixels (16:9), até 5MB. Formatos aceitos: JPG, PNG, WEBP.
    """
    allowed_extensions = {".jpg", ".jpeg", ".png", ".webp"}
    filename = file.filename or ""
    ext = os.path.splitext(filename)[1].lower()

    if ext not in allowed_extensions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Formato de imagem inválido. Use apenas JPG, PNG ou WEBP."
        )

    content = await read_upload_with_limit(file, 5 * 1024 * 1024, "5 MB")
    validate_file_magic_bytes(content, filename)

    # Otimiza e comprime para WebP para carregamento quase instantâneo
    final_content, final_content_type, final_ext = optimize_image(
        image_bytes=content,
        max_width=1280,
        quality=82
    )
    unique_name = f"thumb_{uuid.uuid4().hex[:12]}{final_ext}"

    # 1. Tentar salvar diretamente no Backblaze B2 com cache agressivo
    b2_url = upload_media_file(
        file_bytes=final_content,
        filename=unique_name,
        content_type=final_content_type,
        folder="AreaDeMembros/thumbnails/",
        cache_control="public, max-age=31536000, immutable"
    )
    if b2_url:
        return {"thumbnail_url": b2_url}

    # 2. Fallback local se Backblaze B2 não estiver configurado
    target_path = os.path.join(THUMBNAILS_DIR, unique_name)
    with open(target_path, "wb") as f:
        f.write(final_content)

    return {"thumbnail_url": f"/api/v1/courses/thumbnails/{unique_name}"}


@router.get("/thumbnails/{filename}", include_in_schema=False)
def get_thumbnail(filename: str):
    """Serve uma imagem de thumbnail de curso armazenada localmente no servidor."""
    filepath = safe_resolve_file(THUMBNAILS_DIR, filename, not_found_detail="Imagem não encontrada.")
    return FileResponse(
        str(filepath),
        headers={
            "Cache-Control": "public, max-age=31536000, immutable",
            **SAFE_FILE_HEADERS,
        },
    )


@router.post(
    "/upload-video",
    tags=["Aulas e Conteúdos"],
    summary="Upload de Vídeo de Aula",
    description="Envia arquivo de vídeo (MP4, WebM, MOV, MKV até 2 GB) para a nuvem Backblaze B2 ou servidor local."
)
async def upload_video(
    file: UploadFile = File(...),
    current_user: User = Depends(require_admin_or_superadmin)
):
    """
    Faz upload de arquivo de vídeo da aula diretamente para o Backblaze B2 (ou fallback local).
    Limite máximo: 2 GB (2048 MB). Suporta MP4, WebM, MOV, MKV.
    """
    allowed_extensions = {".mp4", ".webm", ".mov", ".mkv"}
    filename = file.filename or ""
    ext = os.path.splitext(filename)[1].lower()

    if ext not in allowed_extensions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Formato de vídeo inválido. Utilize MP4, WebM, MOV ou MKV."
        )

    content = await read_upload_with_limit(file, 2048 * 1024 * 1024, "2 GB", chunk_size=1024 * 1024)
    validate_file_magic_bytes(content, filename)

    # Otimiza automaticamente para MP4 H.264 com +faststart (se for vídeo real completo)
    final_content, final_content_type, final_ext = optimize_video_bytes(
        video_bytes=content,
        original_ext=ext
    )
    unique_name = f"vid_{uuid.uuid4().hex[:14]}{final_ext}"

    # 1. Tentar salvar diretamente no Backblaze B2 com Cache-Control de 1 ano
    b2_url = upload_media_file(
        file_bytes=final_content,
        filename=unique_name,
        content_type=final_content_type,
        folder="AreaDeMembros/videos/",
        cache_control="public, max-age=31536000, immutable"
    )
    if b2_url:
        return {"video_url": b2_url}

    # 2. Fallback local se Backblaze B2 não estiver configurado
    target_path = os.path.join(VIDEOS_DIR, unique_name)
    with open(target_path, "wb") as f:
        f.write(final_content)

    return {"video_url": f"/api/v1/courses/videos/{unique_name}"}


@router.get(
    "/video-info",
    tags=["Aulas e Conteúdos"],
    summary="Consultar Tamanho e Status de Otimização do Vídeo (Exclusivo Super Admin)",
    description="Retorna tamanho em MB, formato e status de otimização FastStart de um vídeo no Backblaze B2 ou local."
)
def get_video_info(
    video_url: str,
    current_user: User = Depends(require_admin_or_superadmin)
):
    """Retorna metadados de tamanho e otimização do arquivo de vídeo exclusivamente para o Super Admin."""
    if current_user.role != "superadmin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Apenas o Super Administrador pode consultar informações técnicas de tamanho de vídeo."
        )
    return get_video_optimization_info(video_url)


from sqlalchemy.orm import Session
from typing import Optional
from app.core.database import get_db
from app.services.video_optimizer import (
    audit_course_lessons_for_superadmin,
    cancel_video_optimization
)


class StopVideoOptimizationPayload(BaseModel):
    video_url: Optional[str] = None


@router.post(
    "/stop-video-optimization",
    tags=["Aulas e Conteúdos"],
    summary="Interromper Otimização de Vídeo em Andamento (Exclusivo Super Admin)"
)
def stop_video_optimization(
    payload: StopVideoOptimizationPayload,
    current_user: User = Depends(require_admin_or_superadmin)
):
    """Interrompe imediatamente a otimização de vídeo ativa na fila do Super Admin."""
    if current_user.role != "superadmin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Apenas o Super Administrador pode interromper a fila de otimização."
        )
    return cancel_video_optimization(payload.video_url)


@router.get(
    "/{course_id}/superadmin-audit",
    tags=["Aulas e Conteúdos"],
    summary="Auditoria Rápida de Aulas do Curso (Exclusivo Super Admin)",
    description="Retorna diagnóstico de otimização de vídeo, descrição IA, capítulos IA, thumbnail e qualidade de título para todas as aulas do curso."
)
def get_course_superadmin_audit(
    course_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin)
):
    """Retorna o mapa de pendências de auditoria de todas as aulas do curso (exclusivo para o Super Admin)."""
    if current_user.role != "superadmin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Apenas o Super Administrador pode consultar a auditoria técnica das aulas."
        )
    return audit_course_lessons_for_superadmin(course_id, db)


@router.post(
    "/optimize-video",
    tags=["Aulas e Conteúdos"],
    summary="Otimizar Vídeo no Backblaze B2 (FastStart + H.264)",
    description="Aciona em background a transcodificação automática para MP4 H.264 com +faststart após upload direto para o B2."
)
def trigger_video_optimization(
    payload: OptimizeVideoPayload,
    current_user: User = Depends(require_admin_or_superadmin)
):
    """Inicia a otimização assíncrona de um vídeo recém-enviado ao Backblaze B2."""
    if not payload.video_url:
        raise HTTPException(status_code=400, detail="URL do vídeo é obrigatória.")
    trigger_background_video_optimization(payload.video_url)
    return {
        "status": "processing",
        "message": "Otimização do vídeo iniciada automaticamente em segundo plano."
    }


@router.post(
    "/optimize-all-media",
    tags=["Aulas e Conteúdos"],
    summary="Otimizar Todas as Mídias Existentes em Segundo Plano",
    description="Varre e otimiza todos os vídeos (.mov/mp4) e imagens (png/jpg) existentes no banco e B2."
)
def trigger_all_media_optimization(
    current_user: User = Depends(require_admin_or_superadmin)
):
    """Dispara em background a otimização de todas as imagens e vídeos pendentes na plataforma."""
    t = threading.Thread(target=run_pending_media_optimizations, daemon=True)
    t.start()
    return {
        "status": "processing",
        "message": "Otimização em lote de todos os vídeos e imagens iniciada em segundo plano."
    }


def _get_video_media_type(filename_or_url: str) -> str:
    clean = (filename_or_url or "").split("?", 1)[0].split("#", 1)[0]
    ext = os.path.splitext(clean)[1].lower()
    return {
        ".mp4": "video/mp4",
        ".webm": "video/webm",
        ".mov": "video/quicktime",
        ".mkv": "video/x-matroska",
    }.get(ext, "video/mp4")


def _resolve_validated_video_target(video_url: str):
    """
    Valida que a URL ou chave pertence estritamente a vídeos da plataforma (VIDEOS_DIR local ou AreaDeMembros/ no B2),
    prevenindo SSRF para hosts externos ou path traversal ('..').
    """
    if not video_url or not isinstance(video_url, str):
        raise HTTPException(status_code=400, detail="Parâmetro video_url é obrigatório.")
    clean = video_url.strip()
    if ".." in clean or "\\" in clean:
        raise HTTPException(status_code=400, detail="Caminho de vídeo inválido.")

    s3_key = extract_b2_s3_key(clean)
    local_filename = None
    if "/api/v1/courses/videos/" in clean:
        local_filename = os.path.basename(clean.split("/api/v1/courses/videos/", 1)[-1].split("?", 1)[0])
    elif s3_key:
        local_filename = os.path.basename(s3_key)

    if not s3_key and not local_filename:
        raise HTTPException(status_code=400, detail="Origem de vídeo não autorizada para streaming via proxy.")

    local_path = os.path.join(VIDEOS_DIR, local_filename) if local_filename else None
    has_local = bool(local_path and os.path.isfile(local_path))
    return clean, s3_key, local_path if has_local else None


def _stream_proxy_response(target_url: str, range_header: Optional[str]):
    """Entrega o vídeo pelo mesmo domínio da API com suporte a Byte-Range (206 Partial Content)."""
    clean, s3_key, local_path = _resolve_validated_video_target(target_url)

    if local_path:
        return FileResponse(
            local_path,
            media_type=_get_video_media_type(local_path),
            headers={
                "Accept-Ranges": "bytes",
                "Cache-Control": "public, max-age=31536000, immutable",
            },
        )

    b2_obj = fetch_media_object(
        s3_key or clean,
        range_header=range_header,
        max_chunk_bytes=VIDEO_PROXY_MAX_RANGE_CHUNK_BYTES,
    )
    if not b2_obj or not b2_obj.get("body"):
        raise HTTPException(status_code=404, detail="Vídeo não encontrado no armazenamento.")

    body = b2_obj["body"]

    def iter_chunks():
        try:
            while True:
                chunk = body.read(64 * 1024)
                if not chunk:
                    break
                yield chunk
        finally:
            try:
                body.close()
            except Exception:
                pass

    headers = {
        "Accept-Ranges": b2_obj.get("accept_ranges") or "bytes",
        "Cache-Control": "public, max-age=31536000, immutable",
    }
    if b2_obj.get("content_length") is not None:
        headers["Content-Length"] = str(b2_obj["content_length"])
    if b2_obj.get("content_range"):
        headers["Content-Range"] = b2_obj["content_range"]

    return StreamingResponse(
        iter_chunks(),
        status_code=b2_obj.get("status_code", 200),
        media_type=b2_obj.get("content_type") or _get_video_media_type(s3_key or clean),
        headers=headers,
    )


@router.get(
    "/video-stream-probe",
    tags=["Aulas e Conteúdos"],
    summary="Sonda de Disponibilidade e Rota Alternativa do Vídeo",
    description="Verifica pelo servidor se o vídeo está acessível no armazenamento local ou Backblaze B2 e retorna a URL de proxy no mesmo domínio."
)
def probe_video_stream(video_url: str = Query(..., description="URL ou chave do vídeo para diagnóstico")):
    """Diagnostica se a falha do player decorre de bloqueio de rede do aluno ou indisponibilidade do arquivo."""
    clean, s3_key, local_path = _resolve_validated_video_target(video_url)
    proxy_url = build_same_domain_proxy_url(clean) or f"/api/v1/courses/video-proxy?video_url={clean}"

    if local_path:
        return {
            "reachable_from_server": True,
            "storage": "local",
            "proxy_url": proxy_url,
            "content_length": os.path.getsize(local_path),
            "content_type": _get_video_media_type(local_path),
        }

    meta = head_media_object(s3_key or clean)
    if meta:
        return {
            "reachable_from_server": True,
            "storage": "b2",
            "proxy_url": proxy_url,
            "content_length": meta.get("content_length"),
            "content_type": meta.get("content_type") or _get_video_media_type(s3_key or clean),
        }

    return {
        "reachable_from_server": False,
        "storage": "none",
        "proxy_url": proxy_url,
        "content_length": None,
        "content_type": None,
    }


@router.api_route("/video-proxy", methods=["GET", "HEAD"], include_in_schema=False)
def proxy_video_by_query(request: Request, video_url: str = Query(...)):
    """Entrega o stream do vídeo via query parameter no mesmo domínio da plataforma (suporta Byte-Range)."""
    return _stream_proxy_response(video_url, request.headers.get("range"))


@router.api_route("/video-proxy/{s3_path:path}", methods=["GET", "HEAD"], include_in_schema=False)
def proxy_video_by_path(s3_path: str, request: Request):
    """Entrega o stream do vídeo via caminho no mesmo domínio (usado por /cdn-videos/... via Nginx/Cloudflare)."""
    return _stream_proxy_response(s3_path, request.headers.get("range"))


_MEDIA_MIME_BY_EXT = {
    ".webp": "image/webp",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".svg": "image/svg+xml",
    ".ico": "image/x-icon",
    ".mp3": "audio/mpeg",
    ".ogg": "audio/ogg",
    ".wav": "audio/wav",
    ".m4a": "audio/mp4",
    ".webm": "video/webm",
    ".mp4": "video/mp4",
    ".mov": "video/quicktime",
    ".mkv": "video/x-matroska",
    ".pdf": "application/pdf",
}


def _guess_media_content_type(path_or_key: str, b2_content_type: Optional[str] = None) -> str:
    clean = (path_or_key or "").split("?", 1)[0].split("#", 1)[0]
    ext = os.path.splitext(clean)[1].lower()
    inferred = _MEDIA_MIME_BY_EXT.get(ext) or mimetypes.guess_type(clean)[0] or "application/octet-stream"

    if b2_content_type:
        ct_clean = b2_content_type.split(";", 1)[0].strip().lower()
        if ct_clean and ct_clean != "application/octet-stream":
            if ct_clean == "video/mp4" and ext not in {".mp4", ".m4v"} and inferred != "application/octet-stream":
                return inferred
            return ct_clean
    return inferred


def _resolve_validated_media_target(media_path: str):
    """
    Valida que o caminho pertence estritamente à árvore AreaDeMembros/ da plataforma,
    prevenindo SSRF e path traversal ('..').
    """
    if not media_path or not isinstance(media_path, str):
        raise HTTPException(status_code=400, detail="Caminho de mídia obrigatório.")
    clean = media_path.strip().lstrip("/")
    if not clean or ".." in clean or "\\" in clean:
        raise HTTPException(status_code=400, detail="Caminho de mídia inválido.")

    s3_key = extract_b2_s3_key(clean)
    if not s3_key or not s3_key.startswith("AreaDeMembros/") or ".." in s3_key:
        raise HTTPException(status_code=400, detail="Origem de mídia não autorizada.")

    filename = os.path.basename(s3_key)
    local_path = None
    if filename:
        for base_dir in (THUMBNAILS_DIR, ATTACHMENTS_DIR, VIDEOS_DIR):
            candidate = os.path.join(base_dir, filename)
            if os.path.isfile(candidate):
                local_path = candidate
                break

    return s3_key, local_path


@router.api_route("/media-proxy/{s3_path:path}", methods=["GET", "HEAD"], include_in_schema=False)
def proxy_media_by_path(s3_path: str, request: Request):
    """Entrega imagens, áudios, anexos e mídias via caminho no mesmo domínio (usado por /cdn-media/...)."""
    s3_key, local_path = _resolve_validated_media_target(s3_path)

    if local_path:
        return FileResponse(
            local_path,
            media_type=_guess_media_content_type(local_path),
            headers={
                "Accept-Ranges": "bytes",
                "Cache-Control": "public, max-age=2592000, immutable",
                "X-Content-Type-Options": "nosniff",
            },
        )

    b2_obj = fetch_media_object(s3_key, range_header=request.headers.get("range"))
    if not b2_obj or not b2_obj.get("body"):
        raise HTTPException(status_code=404, detail="Mídia não encontrada no armazenamento.")

    body = b2_obj["body"]

    def iter_chunks():
        try:
            while True:
                chunk = body.read(64 * 1024)
                if not chunk:
                    break
                yield chunk
        finally:
            try:
                body.close()
            except Exception:
                pass

    headers = {
        "Accept-Ranges": b2_obj.get("accept_ranges") or "bytes",
        "Cache-Control": "public, max-age=2592000, immutable",
        "X-Content-Type-Options": "nosniff",
    }
    if b2_obj.get("content_length") is not None:
        headers["Content-Length"] = str(b2_obj["content_length"])
    if b2_obj.get("content_range"):
        headers["Content-Range"] = b2_obj["content_range"]

    return StreamingResponse(
        iter_chunks(),
        status_code=b2_obj.get("status_code", 200),
        media_type=_guess_media_content_type(s3_key, b2_obj.get("content_type")),
        headers=headers,
    )


@router.get("/videos/{filename}", include_in_schema=False)
def get_video(filename: str):
    """Serve um arquivo de vídeo de aula armazenado localmente com streaming de mídia e Range Requests."""
    filepath = safe_resolve_file(VIDEOS_DIR, filename, not_found_detail="Vídeo não encontrado.")

    media_type = _get_video_media_type(filepath.name)
    return FileResponse(
        str(filepath),
        media_type=media_type,
        headers={
            "Accept-Ranges": "bytes",
            "Cache-Control": "public, max-age=31536000, immutable",
            **SAFE_FILE_HEADERS,
        }
    )


@router.post(
    "/upload-attachment",
    tags=["Aulas e Conteúdos"],
    summary="Upload de Material Complementar",
    description="Envia documento ou arquivo anexo da aula (PDF, Word, Excel, ZIP até 100 MB)."
)
async def upload_attachment(
    file: UploadFile = File(...),
    current_user: User = Depends(require_admin_or_superadmin)
):
    """Faz upload de material complementar para Backblaze B2 ou pasta local."""
    allowed_extensions = {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".zip", ".rar", ".txt", ".csv"}
    filename = file.filename or ""
    ext = os.path.splitext(filename)[1].lower()

    if ext not in allowed_extensions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Formato de anexo '{ext}' não suportado. Formatos aceitos: PDF, DOC, XLS, PPT, ZIP, TXT, CSV."
        )

    content = await read_upload_with_limit(file, 100 * 1024 * 1024, "100 MB")
    validate_file_magic_bytes(content, filename)

    unique_name = f"att_{uuid.uuid4().hex[:12]}{ext}"

    # 1. Tentar salvar diretamente no Backblaze B2
    b2_url = upload_media_file(
        file_bytes=content,
        filename=unique_name,
        content_type=file.content_type or "application/octet-stream",
        folder="AreaDeMembros/attachments/"
    )
    if b2_url:
        return {
            "attachment_url": b2_url,
            "file_url": b2_url,
            "file_name": filename,
            "title": filename,
            "file_type": ext.lstrip("."),
            "file_size": len(content),
            "file_size_bytes": len(content)
        }

    # 2. Fallback local
    target_path = os.path.join(ATTACHMENTS_DIR, unique_name)
    with open(target_path, "wb") as f:
        f.write(content)

    return {
        "attachment_url": f"/api/v1/courses/attachments/{unique_name}",
        "file_url": f"/api/v1/courses/attachments/{unique_name}",
        "file_name": filename,
        "title": filename,
        "file_type": ext.lstrip("."),
        "file_size": len(content),
        "file_size_bytes": len(content)
    }


@router.get("/attachments/{filename}", include_in_schema=False)
def get_attachment(filename: str):
    """Serve um arquivo anexo armazenado localmente para download seguro."""
    filepath = safe_resolve_file(ATTACHMENTS_DIR, filename, not_found_detail="Arquivo anexo não encontrado.")
    if filepath.name.lower().endswith('.html'):
        return FileResponse(
            str(filepath),
            media_type='text/html; charset=utf-8',
            headers={
                'Content-Disposition': 'inline',
                'Content-Security-Policy': HTML_SANDBOX_CSP,
                **SAFE_FILE_HEADERS,
            },
        )
    return FileResponse(str(filepath), filename=filepath.name, headers=SAFE_FILE_HEADERS)
