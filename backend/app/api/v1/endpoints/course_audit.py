"""Endpoints de API para Auditoria de Integridade e Performance dos Cursos."""
import math
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.v1.endpoints.users_deps import require_superadmin
from app.core.database import get_db
from app.core.logger import logger
from app.models.course import Course
from app.models.course_audit import CourseHealthAudit
from app.models.user import User
from app.services.course_health_audit_service import run_course_health_audit, serialize_audit_record

router = APIRouter(prefix="/course-audit", tags=["Auditoria de Cursos"])


class CourseAuditRunRequest(BaseModel):
    course_id: Optional[int] = None
    check_media_urls: bool = True
    simulate_completion: bool = True


@router.post("/run")
def trigger_course_audit(
    payload: CourseAuditRunRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_superadmin),
):
    """Dispara auditoria manual de integridade e velocidade (todos os cursos ou 1 específico)."""
    if payload.course_id is not None:
        exists = db.query(Course.id).filter(Course.id == payload.course_id).first()
        if not exists:
            raise HTTPException(status_code=404, detail="Curso não encontrado para auditoria.")

    try:
        return run_course_health_audit(
            db,
            course_id=payload.course_id,
            trigger_type="manual",
            triggered_by_user_id=current_user.id,
            check_media_urls=payload.check_media_urls,
            simulate_completion=payload.simulate_completion,
        )
    except HTTPException:
        raise
    except Exception as exc:
        logger.error(f"[CourseAuditAPI] Erro ao executar auditoria manual: {exc}")
        raise HTTPException(status_code=500, detail="Erro ao executar auditoria de cursos.")


@router.get("/history")
def list_course_audit_history(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    status_filter: Optional[str] = Query(None, alias="status"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_superadmin),
):
    """Lista o histórico paginado de auditorias de cursos."""
    query = db.query(CourseHealthAudit)
    if status_filter and status_filter in ("ok", "warning", "critical"):
        query = query.filter(CourseHealthAudit.status == status_filter)

    total = query.count()
    total_pages = max(1, math.ceil(total / limit))
    items = (
        query.order_by(CourseHealthAudit.created_at.desc(), CourseHealthAudit.id.desc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )
    return {
        "items": [serialize_audit_record(item) for item in items],
        "total": total,
        "page": page,
        "limit": limit,
        "total_pages": total_pages,
    }


@router.get("/courses")
def list_auditable_courses(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_superadmin),
):
    """Lista cursos disponíveis para seleção na auditoria pontual."""
    rows = (
        db.query(Course.id, Course.title)
        .filter(Course.item_type != "tool")
        .order_by(Course.order_index.asc(), Course.id.asc())
        .all()
    )
    return [{"id": r.id, "title": r.title} for r in rows]


@router.delete("/history/{audit_id}")
def delete_course_audit_record(
    audit_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_superadmin),
):
    """Remove um registro de auditoria do histórico."""
    record = db.query(CourseHealthAudit).filter(CourseHealthAudit.id == audit_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Registro de auditoria não encontrado.")
    db.delete(record)
    db.commit()
    return {"message": "Registro de auditoria removido com sucesso."}
