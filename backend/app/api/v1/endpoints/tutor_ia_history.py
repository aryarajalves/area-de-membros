"""
Endpoints administrativos do Histórico do Tutor IA organizado por etapas:
1. Listagem paginada de alunos que interagiram com o Tutor IA.
2. Listagem paginada de aulas em que um aluno específico conversou.
3. Mensagens de uma aula específica em ordem cronológica de chat.
"""
from math import ceil
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import case, func
from sqlalchemy.orm import Session

from app.api.v1.endpoints.users import require_admin_or_superadmin
from app.core.database import get_db
from app.core.logger import logger
from app.models.course import Course, Lesson, Module
from app.models.tutor_ia import AiTutorMessage
from app.models.user import User

router = APIRouter(prefix="/tutor-ia", tags=["Tutor IA Interativo"])


def _apply_search_filter(query, search: Optional[str]):
    """Aplica filtro de busca case-insensitive em conteúdo, aluno, curso, módulo e aula."""
    if not search or not search.strip():
        return query
    term = f"%{search.strip().lower()}%"
    return query.filter(
        func.lower(AiTutorMessage.content).like(term)
        | func.lower(User.name).like(term)
        | func.lower(User.email).like(term)
    )


@router.get("/admin/history/students")
def get_admin_tutor_history_students(
    course_id: Optional[int] = Query(None, ge=1),
    search: Optional[str] = Query(None, max_length=150),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin_or_superadmin),
):
    """Lista alunos com histórico no Tutor IA, com contagem de aulas, mensagens e custo total."""
    questions_expr = func.sum(case((AiTutorMessage.role == "user", 1), else_=0)).label("questions_count")
    lessons_expr = func.count(
        func.distinct(AiTutorMessage.course_id * 1000000 + func.coalesce(AiTutorMessage.lesson_id, 0))
    ).label("lessons_count")
    last_msg_expr = func.max(AiTutorMessage.created_at).label("last_message_at")
    cost_expr = func.sum(AiTutorMessage.cost_brl).label("total_cost_brl")
    msgs_expr = func.count(AiTutorMessage.id).label("messages_count")

    base_query = (
        db.query(
            User.id.label("student_id"),
            User.name.label("student_name"),
            User.email.label("student_email"),
            lessons_expr,
            msgs_expr,
            questions_expr,
            cost_expr,
            last_msg_expr,
        )
        .join(AiTutorMessage, User.id == AiTutorMessage.user_id)
    )

    if course_id is not None:
        base_query = base_query.filter(AiTutorMessage.course_id == course_id)
    base_query = _apply_search_filter(base_query, search)

    grouped = base_query.group_by(User.id, User.name, User.email)
    total = int(db.query(func.count()).select_from(grouped.subquery()).scalar() or 0)
    total_pages = max(1, ceil(total / limit)) if total > 0 else 1
    offset = (page - 1) * limit

    rows = (
        grouped.order_by(last_msg_expr.desc(), User.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )

    items = [
        {
            "student_id": row.student_id,
            "student_name": row.student_name,
            "student_email": row.student_email,
            "lessons_count": int(row.lessons_count or 0),
            "messages_count": int(row.messages_count or 0),
            "questions_count": int(row.questions_count or 0),
            "total_cost_brl": round(float(row.total_cost_brl or 0.0), 4),
            "last_message_at": row.last_message_at.isoformat() if row.last_message_at else None,
        }
        for row in rows
    ]

    logger.debug(f"[TUTOR HISTORY] Listados {len(items)}/{total} alunos por admin #{admin.id}")
    return {
        "items": items,
        "total": total,
        "page": page,
        "limit": limit,
        "total_pages": total_pages,
    }


@router.get("/admin/history/students/{student_id}/lessons")
def get_admin_tutor_history_student_lessons(
    student_id: int,
    course_id: Optional[int] = Query(None, ge=1),
    search: Optional[str] = Query(None, max_length=150),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin_or_superadmin),
):
    """Lista as aulas em que um aluno conversou com o Tutor IA, com totais por aula."""
    student = db.query(User).filter(User.id == student_id).first()
    if not student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Aluno não encontrado.")

    questions_expr = func.sum(case((AiTutorMessage.role == "user", 1), else_=0)).label("questions_count")
    last_msg_expr = func.max(AiTutorMessage.created_at).label("last_message_at")
    cost_expr = func.sum(AiTutorMessage.cost_brl).label("total_cost_brl")
    msgs_expr = func.count(AiTutorMessage.id).label("messages_count")

    base_query = (
        db.query(
            AiTutorMessage.course_id.label("course_id"),
            Course.title.label("course_title"),
            Module.id.label("module_id"),
            Module.title.label("module_title"),
            AiTutorMessage.lesson_id.label("lesson_id"),
            Lesson.title.label("lesson_title"),
            msgs_expr,
            questions_expr,
            cost_expr,
            last_msg_expr,
        )
        .outerjoin(Course, AiTutorMessage.course_id == Course.id)
        .outerjoin(Lesson, AiTutorMessage.lesson_id == Lesson.id)
        .outerjoin(Module, Lesson.module_id == Module.id)
        .filter(AiTutorMessage.user_id == student_id)
    )

    if course_id is not None:
        base_query = base_query.filter(AiTutorMessage.course_id == course_id)

    if search and search.strip():
        term = f"%{search.strip().lower()}%"
        base_query = base_query.filter(
            func.lower(AiTutorMessage.content).like(term)
            | func.lower(func.coalesce(Course.title, "")).like(term)
            | func.lower(func.coalesce(Module.title, "")).like(term)
            | func.lower(func.coalesce(Lesson.title, "")).like(term)
        )

    grouped = base_query.group_by(
        AiTutorMessage.course_id,
        Course.title,
        Module.id,
        Module.title,
        AiTutorMessage.lesson_id,
        Lesson.title,
    )
    total = int(db.query(func.count()).select_from(grouped.subquery()).scalar() or 0)
    total_pages = max(1, ceil(total / limit)) if total > 0 else 1
    offset = (page - 1) * limit

    rows = (
        grouped.order_by(
            last_msg_expr.desc(),
            AiTutorMessage.course_id.asc(),
            func.coalesce(AiTutorMessage.lesson_id, 0).asc(),
        )
        .offset(offset)
        .limit(limit)
        .all()
    )

    items = [
        {
            "course_id": row.course_id,
            "course_title": row.course_title or f"Curso #{row.course_id}",
            "module_id": row.module_id,
            "module_title": row.module_title,
            "lesson_id": row.lesson_id,
            "lesson_title": row.lesson_title if row.lesson_id is not None else "Geral do Curso",
            "messages_count": int(row.messages_count or 0),
            "questions_count": int(row.questions_count or 0),
            "total_cost_brl": round(float(row.total_cost_brl or 0.0), 4),
            "last_message_at": row.last_message_at.isoformat() if row.last_message_at else None,
        }
        for row in rows
    ]

    return {
        "student": {
            "id": student.id,
            "name": student.name,
            "email": student.email,
        },
        "items": items,
        "total": total,
        "page": page,
        "limit": limit,
        "total_pages": total_pages,
    }


@router.get("/admin/history/students/{student_id}/messages")
def get_admin_tutor_history_lesson_messages(
    student_id: int,
    course_id: int = Query(..., ge=1),
    lesson_id: Optional[int] = Query(None, ge=1),
    search: Optional[str] = Query(None, max_length=150),
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin_or_superadmin),
):
    """Lista as mensagens trocadas por um aluno em uma aula específica em ordem cronológica."""
    student = db.query(User).filter(User.id == student_id).first()
    if not student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Aluno não encontrado.")

    course = db.query(Course).filter(Course.id == course_id).first()
    lesson = db.query(Lesson).filter(Lesson.id == lesson_id).first() if lesson_id is not None else None
    module = (
        db.query(Module).filter(Module.id == lesson.module_id).first()
        if lesson and lesson.module_id
        else None
    )

    query = db.query(AiTutorMessage).filter(
        AiTutorMessage.user_id == student_id,
        AiTutorMessage.course_id == course_id,
    )
    if lesson_id is not None:
        query = query.filter(AiTutorMessage.lesson_id == lesson_id)
    else:
        query = query.filter(AiTutorMessage.lesson_id.is_(None))

    if search and search.strip():
        term = f"%{search.strip().lower()}%"
        query = query.filter(func.lower(AiTutorMessage.content).like(term))

    total = int(query.count() or 0)
    total_pages = max(1, ceil(total / limit)) if total > 0 else 1
    offset = (page - 1) * limit

    rows = (
        query.order_by(AiTutorMessage.created_at.asc(), AiTutorMessage.id.asc())
        .offset(offset)
        .limit(limit)
        .all()
    )

    items = [
        {
            "id": msg.id,
            "role": msg.role,
            "content": msg.content,
            "image_url": getattr(msg, "image_url", None),
            "prompt_tokens": msg.prompt_tokens,
            "completion_tokens": msg.completion_tokens,
            "cost_brl": round(float(msg.cost_brl or 0.0), 4),
            "feedback_rating": msg.feedback_rating,
            "feedback_text": msg.feedback_text,
            "created_at": msg.created_at.isoformat() if msg.created_at else None,
        }
        for msg in rows
    ]

    return {
        "student": {
            "id": student.id,
            "name": student.name,
            "email": student.email,
        },
        "context": {
            "course_id": course_id,
            "course_title": course.title if course else f"Curso #{course_id}",
            "module_id": module.id if module else None,
            "module_title": module.title if module else None,
            "lesson_id": lesson_id,
            "lesson_title": lesson.title if lesson else "Geral do Curso",
        },
        "items": items,
        "total": total,
        "page": page,
        "limit": limit,
        "total_pages": total_pages,
    }
