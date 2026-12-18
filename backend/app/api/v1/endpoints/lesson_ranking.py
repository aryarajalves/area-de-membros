"""Endpoints administrativos para o Ranking de Desempenho das Aulas."""

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.v1.endpoints.users import require_admin_or_superadmin
from app.core.database import get_db
from app.models.user import User
from app.services.lesson_ranking_service import get_lessons_ranking

router = APIRouter(prefix="/courses", tags=["Ranking de Aulas"])


@router.get(
    "/lessons-ranking",
    summary="Ranking de Desempenho das Aulas (Admin/Superadmin)",
    description=(
        "Retorna o ranking paginado das aulas cruzando avaliações em estrelas, "
        "score ponderado, conclusões, comentários, interações no Tutor IA e relatos."
    ),
)
def list_lessons_ranking(
    page: int = Query(1, ge=1),
    limit: int = Query(15, ge=1, le=100),
    sort_by: str = Query("weighted_score"),
    course_id: Optional[int] = Query(None, ge=1),
    search: Optional[str] = Query(None, max_length=200),
    only_alerts: bool = Query(False),
    only_with_comments: bool = Query(False),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin),
):
    """Lista aulas ranqueadas para análise pedagógica (exige Admin ou Superadmin)."""
    return get_lessons_ranking(
        db=db,
        page=page,
        limit=limit,
        sort_by=sort_by,
        course_id=course_id,
        search=search,
        only_alerts=only_alerts,
        only_with_comments=only_with_comments,
    )
