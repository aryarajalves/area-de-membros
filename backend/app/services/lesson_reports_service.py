from typing import Optional
from sqlalchemy.orm import Session
from sqlalchemy import func, or_

from app.models.user import User
from app.models.course import Course, Module, Lesson, LessonReport
from app.schemas.course import LessonReportResponse, PaginatedLessonReportsResponse


def list_paginated_lesson_reports(
    db: Session,
    page: int = 1,
    limit: int = 20,
    status_filter: Optional[str] = None,
    issue_type: Optional[str] = None,
    search: Optional[str] = None,
) -> PaginatedLessonReportsResponse:
    """Lista relatos de problemas nas aulas com filtros e paginação no banco, além de contadores globais via GROUP BY."""
    status_counts = (
        db.query(LessonReport.status, func.count(LessonReport.id))
        .group_by(LessonReport.status)
        .all()
    )
    pending_count = 0
    resolved_count = 0
    total_reports = 0
    for st, cnt in status_counts:
        count_val = int(cnt or 0)
        total_reports += count_val
        if st == "open":
            pending_count = count_val
        elif st == "resolved":
            resolved_count = count_val

    query = (
        db.query(LessonReport)
        .outerjoin(User, LessonReport.user_id == User.id)
        .outerjoin(Lesson, LessonReport.lesson_id == Lesson.id)
        .outerjoin(Module, Lesson.module_id == Module.id)
        .outerjoin(Course, Module.course_id == Course.id)
    )

    if status_filter and status_filter.strip().lower() not in ("", "all"):
        query = query.filter(LessonReport.status == status_filter.strip().lower())

    if issue_type and issue_type.strip().lower() not in ("", "all"):
        query = query.filter(LessonReport.issue_type == issue_type.strip().lower())

    if search and search.strip():
        pattern = f"%{search.strip()}%"
        query = query.filter(
            or_(
                User.name.ilike(pattern),
                User.email.ilike(pattern),
                Lesson.title.ilike(pattern),
                Course.title.ilike(pattern),
                LessonReport.description.ilike(pattern),
            )
        )

    total = query.count()
    total_pages = max(1, (total + limit - 1) // limit)
    reports = (
        query.order_by(LessonReport.created_at.desc(), LessonReport.id.desc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )

    results = []
    for rep in reports:
        user_name = rep.user.name if rep.user else None
        user_email = rep.user.email if rep.user else None
        user_role = rep.user.role if rep.user else None
        lesson_title = rep.lesson.title if rep.lesson else None
        course_id = rep.lesson.module.course_id if (rep.lesson and rep.lesson.module) else None
        course_title = (
            rep.lesson.module.course.title
            if (rep.lesson and rep.lesson.module and rep.lesson.module.course)
            else None
        )
        module_id = rep.lesson.module_id if rep.lesson else None

        results.append(
            LessonReportResponse(
                id=rep.id,
                lesson_id=rep.lesson_id,
                user_id=rep.user_id,
                issue_type=rep.issue_type,
                description=rep.description,
                status=rep.status,
                created_at=rep.created_at,
                user_name=user_name,
                user_email=user_email,
                user_role=user_role,
                lesson_title=lesson_title,
                course_id=course_id,
                course_title=course_title,
                module_id=module_id,
            )
        )

    return PaginatedLessonReportsResponse(
        items=results,
        total=total,
        page=page,
        limit=limit,
        total_pages=total_pages,
        pending_count=pending_count,
        resolved_count=resolved_count,
        total_reports=total_reports,
    )
