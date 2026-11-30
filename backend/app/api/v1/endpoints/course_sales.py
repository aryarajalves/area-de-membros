from math import ceil
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload
from app.core.database import get_db
from app.core.logger import logger
from app.models.user import User
from app.models.course import Course, CourseSalesClick
from app.schemas.course import CourseSalesClicksListResponse
from app.api.v1.endpoints.users import get_current_user, require_admin_or_superadmin

router = APIRouter(prefix="/courses", tags=["Course Sales Clicks"])


@router.post("/{course_id}/sales-click", status_code=status.HTTP_201_CREATED)
def record_sales_click(
    course_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Registra quando um usuário (aluno ou visitante) clica no curso/produto
    para ir até a página de vendas.
    """
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        logger.warning(f"Tentativa de registrar clique em curso inexistente: course_id={course_id}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Curso não encontrado."
        )

    new_click = CourseSalesClick(
        course_id=course_id,
        user_id=current_user.id
    )
    db.add(new_click)
    db.commit()
    db.refresh(new_click)

    logger.info(
        f"Clique de interesse registrado na página de vendas: "
        f"user_id={current_user.id} ({current_user.email}), "
        f"course_id={course_id} ('{course.title}')"
    )

    # Dispara funis com gatilho de interesse em curso (acontece 1 única vez por aluno)
    try:
        from app.services.funnel_service import dispatch_course_interest_funnels
        dispatch_course_interest_funnels(db=db, student_id=current_user.id, course_id=course_id)
    except Exception as funnel_err:
        logger.warning(f"Falha ao acionar funis de interesse para o aluno {current_user.id}: {funnel_err}")

    return {
        "status": "success",
        "message": "Clique na página de vendas registrado com sucesso.",
        "id": new_click.id,
        "course_id": course_id,
        "user_id": current_user.id
    }


@router.get("/{course_id}/sales-clicks", response_model=CourseSalesClicksListResponse)
def get_course_sales_clicks(
    course_id: int,
    page: int = Query(1, ge=1, description="Página de leads"),
    limit: int = Query(6, ge=1, le=100, description="Quantidade de leads por página (máx 100)"),
    search: Optional[str] = Query(None, description="Busca por nome ou e-mail do aluno"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_superadmin),
):
    """
    Retorna de forma paginada por lead os alunos que clicaram na página de vendas do curso.
    """
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Curso não encontrado."
        )

    total_clicks = (
        db.query(func.count(CourseSalesClick.id))
        .filter(CourseSalesClick.course_id == course_id)
        .scalar()
        or 0
    )

    lead_base = (
        db.query(
            CourseSalesClick.user_id.label("user_id"),
            func.max(CourseSalesClick.created_at).label("last_click_at"),
        )
        .join(User, User.id == CourseSalesClick.user_id)
        .filter(CourseSalesClick.course_id == course_id)
    )

    if search and search.strip():
        pat = f"%{search.strip()}%"
        lead_base = lead_base.filter(or_(User.name.ilike(pat), User.email.ilike(pat)))

    lead_grouped = lead_base.group_by(CourseSalesClick.user_id)
    total_leads = db.query(func.count()).select_from(lead_grouped.subquery()).scalar() or 0
    total_pages = max(1, ceil(total_leads / limit))
    safe_page = max(1, min(page, total_pages))

    lead_rows = (
        lead_grouped
        .order_by(func.max(CourseSalesClick.created_at).desc(), CourseSalesClick.user_id.desc())
        .offset((safe_page - 1) * limit)
        .limit(limit)
        .all()
    )
    page_user_ids = [r.user_id for r in lead_rows]

    clicks = []
    if page_user_ids:
        clicks = (
            db.query(CourseSalesClick)
            .options(joinedload(CourseSalesClick.user))
            .filter(
                CourseSalesClick.course_id == course_id,
                CourseSalesClick.user_id.in_(page_user_ids),
            )
            .order_by(CourseSalesClick.created_at.desc(), CourseSalesClick.id.desc())
            .all()
        )

    logger.info(
        f"Histórico de cliques consultado: course_id={course_id} ('{course.title}') "
        f"por {current_user.email} (leads={total_leads}, cliques={total_clicks}, page={safe_page})"
    )

    return CourseSalesClicksListResponse(
        course_id=course.id,
        course_title=course.title,
        total_clicks=total_clicks,
        total=total_leads,
        page=safe_page,
        limit=limit,
        total_pages=total_pages,
        clicks=clicks
    )
