"""
Serviço de Armazenamento S3 (Backblaze B2 / AWS S3) para Backups do PostgreSQL.
"""
import io
import os
import boto3
from botocore.config import Config
from botocore.exceptions import ClientError
from typing import Optional

from app.core.config import settings
from app.core.logger import logger

VIDEO_PROXY_MAX_RANGE_CHUNK_BYTES = 4 * 1024 * 1024  # 4 MB por resposta parcial 206


def get_s3_client(read_timeout: int = 10):
    """Retorna o cliente S3 configurado para o Backblaze B2."""
    endpoint = settings.EFFECTIVE_B2_ENDPOINT_URL
    if not endpoint or not settings.B2_KEY_ID or not settings.B2_APPLICATION_KEY:
        logger.warning(
            f"[B2 Storage] Credenciais incompletas: endpoint={bool(endpoint)}, "
            f"key_id={bool(settings.B2_KEY_ID)}, app_key={bool(settings.B2_APPLICATION_KEY)}"
        )
        return None
    try:
        return boto3.client(
            "s3",
            endpoint_url=endpoint,
            aws_access_key_id=settings.B2_KEY_ID,
            aws_secret_access_key=settings.B2_APPLICATION_KEY,
            config=Config(
                signature_version="s3v4",
                s3={"addressing_style": "virtual"},
                connect_timeout=5,
                read_timeout=read_timeout,
                retries={"max_attempts": 2}
            ),
        )
    except Exception as e:
        logger.error(f"[B2 Storage] Erro ao inicializar cliente S3/B2: {e}")
        return None

def check_b2_connection() -> dict:
    """Verifica se as credenciais do Backblaze B2 estão configuradas e se o bucket está acessível."""
    endpoint = settings.EFFECTIVE_B2_ENDPOINT_URL
    if not endpoint or not settings.B2_KEY_ID or not settings.B2_APPLICATION_KEY or not settings.B2_BUCKET_NAME:
        return {
            "connected": False,
            "status": "Não Configurado",
            "message": "Credenciais do Backblaze B2 não foram preenchidas no .env",
            "bucket": settings.B2_BUCKET_NAME or "—"
        }
    
    s3 = get_s3_client()
    if not s3:
        return {
            "connected": False,
            "status": "Erro de Cliente",
            "message": "Falha ao instanciar cliente S3",
            "bucket": settings.B2_BUCKET_NAME
        }

    try:
        s3.head_bucket(Bucket=settings.B2_BUCKET_NAME)
        return {
            "connected": True,
            "status": "Conectado",
            "message": "Sincronização em nuvem ativa",
            "bucket": settings.B2_BUCKET_NAME
        }
    except ClientError as e:
        logger.error(f"Erro ao conectar ao bucket {settings.B2_BUCKET_NAME}: {e}")
        return {
            "connected": False,
            "status": "Erro de Conexão",
            "message": str(e),
            "bucket": settings.B2_BUCKET_NAME
        }
    except Exception as e:
        logger.error(f"Erro inesperado no check_b2_connection: {e}")
        return {
            "connected": False,
            "status": "Desconectado",
            "message": str(e),
            "bucket": settings.B2_BUCKET_NAME
        }

def upload_backup_file(file_bytes: bytes, filename: str, folder: str = None) -> str:
    """Faz upload do arquivo compactado de backup para o bucket S3/B2."""
    s3 = get_s3_client()
    target_folder = folder or settings.B2_FOLDER
    if not target_folder.endswith("/"):
        target_folder += "/"
    s3_key = f"{target_folder}{filename}"

    if s3 and settings.B2_BUCKET_NAME:
        try:
            s3.put_object(
                Bucket=settings.B2_BUCKET_NAME,
                Key=s3_key,
                Body=file_bytes,
                ContentType="application/gzip"
            )
            logger.info(f"Backup {filename} enviado com sucesso para o bucket {settings.B2_BUCKET_NAME} chave {s3_key}")
            return s3_key
        except Exception as e:
            logger.error(f"Erro ao enviar backup para S3/B2: {e}")
            # Se falhar no upload remoto, salva localmente em /app/backups_local/
            pass

    # Fallback local se S3 não estiver configurado
    local_dir = "/app/backups_local"
    os.makedirs(local_dir, exist_ok=True)
    local_path = os.path.join(local_dir, filename)
    with open(local_path, "wb") as f:
        f.write(file_bytes)
    logger.info(f"Backup {filename} salvo localmente em {local_path} (S3 não configurado ou offline)")
    return s3_key

def download_backup_file(s3_key: str, filename: str) -> bytes:
    """Baixa o arquivo de backup do S3 ou do fallback local."""
    s3 = get_s3_client()
    if s3 and settings.B2_BUCKET_NAME:
        try:
            response = s3.get_object(Bucket=settings.B2_BUCKET_NAME, Key=s3_key)
            return response["Body"].read()
        except Exception as e:
            logger.error(f"Erro ao baixar {s3_key} do S3/B2: {e}")

    # Fallback local
    local_path = os.path.join("/app/backups_local", filename)
    if os.path.exists(local_path):
        with open(local_path, "rb") as f:
            return f.read()
    raise FileNotFoundError(f"Arquivo de backup {filename} não foi encontrado no S3 nem no armazenamento local.")

def delete_backup_file(s3_key: str, filename: str) -> bool:
    """Exclui o arquivo de backup do bucket S3 e do armazenamento local."""
    s3 = get_s3_client()
    if s3 and settings.B2_BUCKET_NAME:
        try:
            s3.delete_object(Bucket=settings.B2_BUCKET_NAME, Key=s3_key)
            logger.info(f"Arquivo {s3_key} deletado do S3/B2 com sucesso")
        except Exception as e:
            logger.error(f"Erro ao deletar {s3_key} do S3/B2: {e}")

    local_path = os.path.join("/app/backups_local", filename)
    if os.path.exists(local_path):
        try:
            os.remove(local_path)
        except Exception:
            pass
    return True

def rename_backup_file(old_s3_key: str, old_filename: str, new_filename: str, folder: str = None) -> str:
    """Renomeia um arquivo no bucket S3 (copy + delete) e no armazenamento local."""
    target_folder = folder or settings.B2_FOLDER
    if not target_folder.endswith("/"):
        target_folder += "/"
    new_s3_key = f"{target_folder}{new_filename}"

    s3 = get_s3_client()
    if s3 and settings.B2_BUCKET_NAME:
        try:
            # No S3 a renomeação é realizada copiando para a nova chave e excluindo a antiga
            copy_source = {"Bucket": settings.B2_BUCKET_NAME, "Key": old_s3_key}
            s3.copy_object(CopySource=copy_source, Bucket=settings.B2_BUCKET_NAME, Key=new_s3_key)
            s3.delete_object(Bucket=settings.B2_BUCKET_NAME, Key=old_s3_key)
            logger.info(f"Arquivo renomeado no S3 de {old_s3_key} para {new_s3_key}")
        except Exception as e:
            logger.error(f"Erro ao renomear arquivo no S3: {e}")

    # Fallback local
    old_local = os.path.join("/app/backups_local", old_filename)
    new_local = os.path.join("/app/backups_local", new_filename)
    if os.path.exists(old_local):
        try:
            os.rename(old_local, new_local)
        except Exception as e:
            logger.error(f"Erro ao renomear arquivo local: {e}")

    return new_s3_key


def upload_media_file(
    file_bytes: bytes,
    filename: str,
    content_type: str,
    folder: str = "AreaDeMembros/videos/",
    cache_control: str = "public, max-age=31536000, immutable"
) -> str:
    """
    Faz upload de arquivo de mídia (vídeo de aula ou thumbnail de curso) para o Backblaze B2.
    Retorna a URL pública/direta do arquivo no Backblaze B2, ou None se falhar.
    """
    s3 = get_s3_client()
    target_folder = folder
    if not target_folder.endswith("/"):
        target_folder += "/"
    s3_key = f"{target_folder}{filename}"

    if s3 and settings.B2_BUCKET_NAME:
        try:
            put_args = {
                "Bucket": settings.B2_BUCKET_NAME,
                "Key": s3_key,
                "Body": file_bytes,
                "ContentType": content_type
            }
            if cache_control:
                put_args["CacheControl"] = cache_control
            s3.put_object(**put_args)
            # URL de acesso direto ao Backblaze B2
            if settings.BACKBLAZE_CDN_URL:
                base_url = settings.BACKBLAZE_CDN_URL.rstrip("/")
                if settings.B2_BUCKET_NAME not in base_url:
                    media_url = f"{base_url}/{settings.B2_BUCKET_NAME}/{s3_key}"
                else:
                    media_url = f"{base_url}/{s3_key}"
            else:
                endpoint = (settings.EFFECTIVE_B2_ENDPOINT_URL or "").rstrip("/")
                media_url = f"{endpoint}/{settings.B2_BUCKET_NAME}/{s3_key}"

            # Se houver CDN de vídeo/mídia configurada, transforma na URL de CDN
            from app.services.cdn_service import resolve_video_cdn_url
            media_url = resolve_video_cdn_url(media_url)

            logger.info(f"Mídia {filename} enviada para Backblaze B2 com sucesso: {media_url}")
            return media_url
        except Exception as e:
            logger.error(f"Erro ao enviar mídia {filename} para Backblaze B2: {e}")

    return None


def delete_media_file(media_url: str) -> bool:
    """Exclui um arquivo de mídia do Backblaze B2 caso esteja armazenado lá."""
    if not media_url:
        return False
    s3 = get_s3_client()
    if not s3 or not settings.B2_BUCKET_NAME:
        return False

    try:
        # Se for uma URL do Backblaze B2 contendo a chave
        if settings.B2_BUCKET_NAME in media_url and "AreaDeMembros/" in media_url:
            s3_key = media_url.split(f"{settings.B2_BUCKET_NAME}/")[-1]
            s3.delete_object(Bucket=settings.B2_BUCKET_NAME, Key=s3_key)
            logger.info(f"Mídia {s3_key} deletada do Backblaze B2 com sucesso.")
            return True
    except Exception as e:
        logger.error(f"Erro ao excluir mídia {media_url} do Backblaze B2: {e}")

    return False


def _resolve_b2_s3_key(media_url: str):
    """Resolve a chave S3 do Backblaze B2 de forma segura usando extract_b2_s3_key ou fallback por bucket."""
    if not media_url or not isinstance(media_url, str):
        return None
    from app.services.cdn_service import extract_b2_s3_key
    s3_key = extract_b2_s3_key(media_url)
    if s3_key:
        return s3_key
    if settings.B2_BUCKET_NAME and settings.B2_BUCKET_NAME in media_url and "AreaDeMembros/" in media_url:
        return media_url.split(f"{settings.B2_BUCKET_NAME}/")[-1].split("?")[0]
    return None


def head_media_object(media_url: str):
    """Consulta metadados (existência, tamanho e content-type) de uma mídia no Backblaze B2."""
    s3_key = _resolve_b2_s3_key(media_url)
    if not s3_key:
        return None
    s3 = get_s3_client()
    if not s3 or not settings.B2_BUCKET_NAME:
        return None
    try:
        head = s3.head_object(Bucket=settings.B2_BUCKET_NAME, Key=s3_key)
        return {
            "s3_key": s3_key,
            "content_type": head.get("ContentType") or "video/mp4",
            "content_length": head.get("ContentLength"),
            "accept_ranges": head.get("AcceptRanges") or "bytes",
        }
    except Exception as e:
        logger.warning(f"[B2 Probe] Falha ao consultar metadados de {s3_key}: {e}")
        return None


def normalize_streaming_range_header(
    range_header: Optional[str],
    max_chunk_bytes: Optional[int] = None,
) -> Optional[str]:
    """
    Normaliza o cabeçalho HTTP Range e limita requisições abertas (ex.: bytes=0-)
    ou muito grandes a blocos de até `max_chunk_bytes` para evitar conexões longas e timeouts.
    """
    if not range_header or not isinstance(range_header, str):
        return None
    clean = range_header.strip()
    if not clean.lower().startswith("bytes="):
        return None

    spec = clean[6:].split(",", 1)[0].strip()
    if not spec or "-" not in spec:
        return None

    if not max_chunk_bytes or max_chunk_bytes <= 0:
        return f"bytes={spec}"

    start_str, end_str = spec.split("-", 1)
    start_str = start_str.strip()
    end_str = end_str.strip()

    # Range de sufixo (ex.: bytes=-1024)
    if not start_str:
        if end_str.isdigit():
            return f"bytes=-{end_str}"
        return None

    if not start_str.isdigit():
        return None
    start = int(start_str)

    # Range aberto (ex.: bytes=0-) -> fatia em até max_chunk_bytes
    if not end_str:
        end = start + max_chunk_bytes - 1
        return f"bytes={start}-{end}"

    if not end_str.isdigit():
        return None
    end = int(end_str)
    if end < start:
        return None

    if (end - start + 1) > max_chunk_bytes:
        end = start + max_chunk_bytes - 1
    return f"bytes={start}-{end}"


def fetch_media_object(
    media_url: str,
    range_header: str = None,
    max_chunk_bytes: Optional[int] = None,
):
    """Baixa o stream de uma mídia armazenada no Backblaze B2 (com suporte a Byte-Range) para entrega via proxy."""
    s3_key = _resolve_b2_s3_key(media_url)
    if not s3_key:
        return None
    s3 = get_s3_client(read_timeout=60)
    if not s3 or not settings.B2_BUCKET_NAME:
        return None

    try:
        get_kwargs = {"Bucket": settings.B2_BUCKET_NAME, "Key": s3_key}
        effective_range = normalize_streaming_range_header(
            range_header,
            max_chunk_bytes=max_chunk_bytes,
        )
        if effective_range:
            get_kwargs["Range"] = effective_range

        obj = s3.get_object(**get_kwargs)
        content_range = obj.get("ContentRange")
        return {
            "body": obj["Body"],
            "content_type": obj.get("ContentType") or "video/mp4",
            "content_length": obj.get("ContentLength"),
            "content_range": content_range,
            "accept_ranges": obj.get("AcceptRanges") or "bytes",
            "status_code": 206 if (effective_range and content_range) else 200,
        }
    except Exception as e:
        logger.error(f"Erro ao buscar mídia {media_url} no Backblaze B2: {e}")

    return None


_b2_cors_configured = False


def build_b2_public_url(s3_key: str) -> str:
    """Constrói a URL pública/CDN de um arquivo armazenado no Backblaze B2 a partir de sua s3_key."""
    if settings.BACKBLAZE_CDN_URL:
        base_url = settings.BACKBLAZE_CDN_URL.rstrip("/")
        if settings.B2_BUCKET_NAME not in base_url:
            return f"{base_url}/{settings.B2_BUCKET_NAME}/{s3_key}"
        return f"{base_url}/{s3_key}"
    endpoint = (settings.EFFECTIVE_B2_ENDPOINT_URL or "").rstrip("/")
    return f"{endpoint}/{settings.B2_BUCKET_NAME}/{s3_key}"


def configure_b2_cors():
    """Configura regras de CORS no bucket Backblaze B2 para permitir uploads e streaming de vídeo com Range Requests."""
    global _b2_cors_configured
    if _b2_cors_configured:
        return
    s3 = get_s3_client()
    if not s3 or not settings.B2_BUCKET_NAME:
        return
    try:
        cors_config = {
            'CORSRules': [{
                'AllowedHeaders': ['*'],
                'AllowedMethods': ['GET', 'PUT', 'POST', 'HEAD'],
                'AllowedOrigins': ['*'],
                'ExposeHeaders': ['ETag', 'Accept-Ranges', 'Content-Range', 'Content-Length'],
                'MaxAgeSeconds': 3600
            }]
        }
        s3.put_bucket_cors(Bucket=settings.B2_BUCKET_NAME, CORSConfiguration=cors_config)
        _b2_cors_configured = True
        logger.info(f"[B2] Regras de CORS configuradas com sucesso no bucket {settings.B2_BUCKET_NAME}.")
    except Exception as e:
        logger.warning(f"[B2] Não foi possível configurar CORS automaticamente no bucket: {e}")


def generate_presigned_upload_url(filename: str, content_type: str, folder: str = "AreaDeMembros/videos/", expires_in: int = 7200) -> dict:
    """
    Gera uma URL pré-assinada temporária para upload direto do navegador ao Backblaze B2 (S3 API).
    Evita que o vídeo passe pelo Nginx/FastAPI na VPS, eliminando timeouts e economizando recursos.
    """
    s3 = get_s3_client()
    if not s3 or not settings.B2_BUCKET_NAME:
        logger.warning(
            f"[B2 Storage] Não foi possível gerar Presigned URL. "
            f"s3_client_ativo={bool(s3)}, bucket_name='{settings.B2_BUCKET_NAME or ''}'. "
            f"Verifique se as credenciais do Backblaze B2 estão configuradas."
        )
        return None

    target_folder = folder
    if not target_folder.endswith("/"):
        target_folder += "/"
    s3_key = f"{target_folder}{filename}"

    try:
        # Garante configuração de CORS no bucket
        try:
            configure_b2_cors()
        except Exception:
            pass

        presigned_url = s3.generate_presigned_url(
            ClientMethod="put_object",
            Params={
                "Bucket": settings.B2_BUCKET_NAME,
                "Key": s3_key,
                "ContentType": content_type
            },
            ExpiresIn=expires_in
        )

        if settings.BACKBLAZE_CDN_URL:
            base_url = settings.BACKBLAZE_CDN_URL.rstrip("/")
            if settings.B2_BUCKET_NAME not in base_url:
                media_url = f"{base_url}/{settings.B2_BUCKET_NAME}/{s3_key}"
            else:
                media_url = f"{base_url}/{s3_key}"
        else:
            endpoint = (settings.EFFECTIVE_B2_ENDPOINT_URL or "").rstrip("/")
            media_url = f"{endpoint}/{settings.B2_BUCKET_NAME}/{s3_key}"

        from app.services.cdn_service import resolve_video_cdn_url
        media_url = resolve_video_cdn_url(media_url)

        logger.info(f"[B2 Storage] Presigned URL gerada com sucesso para {s3_key}")
        return {
            "upload_url": presigned_url,
            "video_url": media_url,
            "s3_key": s3_key,
            "method": "PUT"
        }
    except Exception as e:
        logger.error(f"[B2 Storage] Erro ao gerar presigned URL do Backblaze B2 para {filename}: {e}")
        return None
