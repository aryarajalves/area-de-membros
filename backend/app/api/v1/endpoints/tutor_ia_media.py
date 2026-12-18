from fastapi import APIRouter, Depends, File, Request, UploadFile

from app.api.v1.endpoints.users import get_current_user
from app.core.ai_security import get_tutor_rate_limit_key
from app.core.limiter import limiter
from app.models.user import User
from app.services.tutor_media_service import process_tutor_image_upload

router = APIRouter(prefix="/tutor-ia", tags=["Tutor IA Interativo"])


@router.post("/upload-image")
@limiter.limit("20/minute", key_func=get_tutor_rate_limit_key)
async def upload_tutor_image(
    request: Request,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
):
    """Faz upload seguro de uma imagem ou print para envio no Tutor IA."""
    return await process_tutor_image_upload(file)
