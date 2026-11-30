from typing import List
from sqlalchemy.orm import Session
from fastapi import HTTPException

from app.models.user import User
from app.models.course import Course, Module, Lesson, LessonProgress
from app.schemas.student import StudentLessonActivityItem, PaginatedStudentLessonHistoryResponse


def get_paginated_student_course_history(
    db: Session,
    student_id: int,
    course_id: int,
    page: int = 1,
    limit: int = 20,
) -> PaginatedStudentLessonHistoryResponse:
    """Retorna o histórico cronológico paginado de aulas concluídas por um aluno em um curso."""
    student = db.query(User).filter(User.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Aluno não encontrado.")

    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Curso não encontrado.")

    modules = (
        db.query(Module)
        .filter(Module.course_id == course_id)
        .order_by(Module.order_index.asc(), Module.id.asc())
        .all()
    )
    module_info_map = {
        m.id: {"order": idx + 1, "title": m.title}
        for idx, m in enumerate(modules)
    }

    base_query = (
        db.query(LessonProgress, Lesson, Module)
        .join(Lesson, LessonProgress.lesson_id == Lesson.id)
        .join(Module, Lesson.module_id == Module.id)
        .filter(
            Module.course_id == course_id,
            LessonProgress.user_id == student_id,
            LessonProgress.is_completed == True,
        )
    )

    total = base_query.count()
    total_pages = max(1, (total + limit - 1) // limit)
    rows = (
        base_query.order_by(
            LessonProgress.completed_at.desc(),
            LessonProgress.updated_at.desc(),
            LessonProgress.id.desc(),
        )
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )

    activities: List[StudentLessonActivityItem] = []
    for pr, lesson, module in rows:
        mod_info = module_info_map.get(lesson.module_id, {})
        activities.append(
            StudentLessonActivityItem(
                lesson_id=pr.lesson_id,
                lesson_title=lesson.title or "Aula Desconhecida",
                module_id=lesson.module_id,
                module_order=mod_info.get("order"),
                module_title=mod_info.get("title") or (module.title if module else None),
                is_completed=pr.is_completed,
                completed_at=pr.completed_at or pr.updated_at or pr.created_at,
                updated_at=pr.updated_at,
            )
        )

    return PaginatedStudentLessonHistoryResponse(
        items=activities,
        total=total,
        page=page,
        limit=limit,
        total_pages=total_pages,
    )
