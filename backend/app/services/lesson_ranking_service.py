"""Serviço de agregação e ranqueamento de desempenho das aulas."""

import math
from typing import Dict, List, Optional

from sqlalchemy import case, desc, func, or_
from sqlalchemy.orm import Session

from app.core.logger import logger
from app.models.course import (
    Course,
    Lesson,
    LessonComment,
    LessonProgress,
    LessonRating,
    LessonReport,
    Module,
)
from app.models.tutor_ia import AiTutorMessage
from app.models.user import User

BAYESIAN_PRIOR_WEIGHT = 3.0
DEFAULT_PRIOR_AVG = 4.0
ALERT_RATING_THRESHOLD = 3.5

ALLOWED_SORT_OPTIONS = {"weighted_score", "worst", "most_rated", "most_completed"}


def _build_lesson_metric_subqueries(db: Session):
    """Constrói subqueries agregadas por lesson_id para evitar N+1 e carga em memória."""
    rating_subq = (
        db.query(
            LessonRating.lesson_id.label("lesson_id"),
            func.avg(LessonRating.rating).label("avg_rating"),
            func.count(LessonRating.id).label("total_ratings"),
            func.sum(
                case(
                    (
                        LessonRating.comment.isnot(None) & (func.trim(LessonRating.comment) != ""),
                        1,
                    ),
                    else_=0,
                )
            ).label("rating_comments_count"),
        )
        .filter(LessonRating.rating > 0)
        .group_by(LessonRating.lesson_id)
        .subquery()
    )

    progress_subq = (
        db.query(
            LessonProgress.lesson_id.label("lesson_id"),
            func.count(LessonProgress.id).label("completions_count"),
        )
        .filter(LessonProgress.is_completed.is_(True))
        .group_by(LessonProgress.lesson_id)
        .subquery()
    )

    comments_subq = (
        db.query(
            LessonComment.lesson_id.label("lesson_id"),
            func.count(LessonComment.id).label("lesson_comments_count"),
        )
        .group_by(LessonComment.lesson_id)
        .subquery()
    )

    reports_subq = (
        db.query(
            LessonReport.lesson_id.label("lesson_id"),
            func.count(LessonReport.id).label("total_reports_count"),
            func.sum(case((LessonReport.status == "open", 1), else_=0)).label("open_reports_count"),
        )
        .group_by(LessonReport.lesson_id)
        .subquery()
    )

    tutor_subq = (
        db.query(
            AiTutorMessage.lesson_id.label("lesson_id"),
            func.count(AiTutorMessage.id).label("tutor_questions_count"),
            func.sum(case((AiTutorMessage.feedback_rating == "like", 1), else_=0)).label("tutor_likes_count"),
            func.sum(case((AiTutorMessage.feedback_rating == "dislike", 1), else_=0)).label("tutor_dislikes_count"),
        )
        .filter(AiTutorMessage.role == "assistant", AiTutorMessage.lesson_id.isnot(None))
        .group_by(AiTutorMessage.lesson_id)
        .subquery()
    )

    return rating_subq, progress_subq, comments_subq, reports_subq, tutor_subq


def _fetch_recent_rating_comments(db: Session, lesson_ids: List[int], per_lesson_limit: int = 2) -> Dict[int, List[dict]]:
    """Busca até `per_lesson_limit` comentários recentes de avaliação para os IDs da página atual."""
    if not lesson_ids:
        return {}

    rows = (
        db.query(LessonRating, User)
        .join(User, User.id == LessonRating.user_id)
        .filter(
            LessonRating.lesson_id.in_(lesson_ids),
            LessonRating.rating > 0,
            LessonRating.comment.isnot(None),
            func.trim(LessonRating.comment) != "",
        )
        .order_by(LessonRating.updated_at.desc(), LessonRating.id.desc())
        .all()
    )

    grouped: Dict[int, List[dict]] = {}
    for rating_row, user_row in rows:
        bucket = grouped.setdefault(rating_row.lesson_id, [])
        if len(bucket) < per_lesson_limit:
            bucket.append(
                {
                    "id": rating_row.id,
                    "user_name": user_row.name,
                    "rating": rating_row.rating,
                    "comment": rating_row.comment,
                    "created_at": rating_row.updated_at.isoformat() if rating_row.updated_at else None,
                }
            )
    return grouped


def get_lessons_ranking(
    db: Session,
    page: int = 1,
    limit: int = 15,
    sort_by: str = "weighted_score",
    course_id: Optional[int] = None,
    search: Optional[str] = None,
    only_alerts: bool = False,
    only_with_comments: bool = False,
) -> dict:
    """Retorna ranking paginado de aulas cruzando avaliações, conclusões, comentários, Tutor IA e relatos."""
    try:
        safe_sort = sort_by if sort_by in ALLOWED_SORT_OPTIONS else "weighted_score"
        safe_page = max(1, page)
        safe_limit = min(max(1, limit), 100)

        global_stats = (
            db.query(
                func.avg(LessonRating.rating),
                func.count(LessonRating.id),
                func.count(func.distinct(LessonRating.lesson_id)),
            )
            .filter(LessonRating.rating > 0)
            .first()
        )
        raw_global_avg = float(global_stats[0]) if global_stats and global_stats[0] is not None else 0.0
        total_global_ratings = int(global_stats[1]) if global_stats and global_stats[1] is not None else 0
        rated_lessons_count = int(global_stats[2]) if global_stats and global_stats[2] is not None else 0
        prior_avg = raw_global_avg if raw_global_avg > 0 else DEFAULT_PRIOR_AVG

        rating_subq, progress_subq, comments_subq, reports_subq, tutor_subq = _build_lesson_metric_subqueries(db)

        avg_expr = func.coalesce(rating_subq.c.avg_rating, 0.0)
        cnt_expr = func.coalesce(rating_subq.c.total_ratings, 0)
        rating_comments_expr = func.coalesce(rating_subq.c.rating_comments_count, 0)
        completions_expr = func.coalesce(progress_subq.c.completions_count, 0)
        lesson_comments_expr = func.coalesce(comments_subq.c.lesson_comments_count, 0)
        total_reports_expr = func.coalesce(reports_subq.c.total_reports_count, 0)
        open_reports_expr = func.coalesce(reports_subq.c.open_reports_count, 0)
        tutor_questions_expr = func.coalesce(tutor_subq.c.tutor_questions_count, 0)
        tutor_likes_expr = func.coalesce(tutor_subq.c.tutor_likes_count, 0)
        tutor_dislikes_expr = func.coalesce(tutor_subq.c.tutor_dislikes_count, 0)

        weighted_expr = case(
            (
                cnt_expr > 0,
                ((cnt_expr * avg_expr) + (BAYESIAN_PRIOR_WEIGHT * prior_avg))
                / (cnt_expr + BAYESIAN_PRIOR_WEIGHT),
            ),
            else_=0.0,
        )

        is_alert_expr = or_(
            (cnt_expr > 0) & (avg_expr < ALERT_RATING_THRESHOLD),
            open_reports_expr > 0,
        )

        base_query = (
            db.query(
                Lesson.id.label("lesson_id"),
                Lesson.title.label("lesson_title"),
                Module.id.label("module_id"),
                Module.title.label("module_title"),
                Course.id.label("course_id"),
                Course.title.label("course_title"),
                avg_expr.label("average_rating"),
                cnt_expr.label("total_ratings"),
                rating_comments_expr.label("rating_comments_count"),
                weighted_expr.label("weighted_score"),
                completions_expr.label("completions_count"),
                lesson_comments_expr.label("lesson_comments_count"),
                total_reports_expr.label("total_reports_count"),
                open_reports_expr.label("open_reports_count"),
                tutor_questions_expr.label("tutor_questions_count"),
                tutor_likes_expr.label("tutor_likes_count"),
                tutor_dislikes_expr.label("tutor_dislikes_count"),
            )
            .join(Module, Module.id == Lesson.module_id)
            .join(Course, Course.id == Module.course_id)
            .outerjoin(rating_subq, rating_subq.c.lesson_id == Lesson.id)
            .outerjoin(progress_subq, progress_subq.c.lesson_id == Lesson.id)
            .outerjoin(comments_subq, comments_subq.c.lesson_id == Lesson.id)
            .outerjoin(reports_subq, reports_subq.c.lesson_id == Lesson.id)
            .outerjoin(tutor_subq, tutor_subq.c.lesson_id == Lesson.id)
        )

        if course_id:
            base_query = base_query.filter(Course.id == course_id)

        if search and search.strip():
            term = f"%{search.strip()}%"
            base_query = base_query.filter(
                or_(
                    Lesson.title.ilike(term),
                    Module.title.ilike(term),
                    Course.title.ilike(term),
                )
            )

        # Contagem de aulas em alerta antes do filtro only_alerts (respeitando curso/busca)
        alert_lessons_count = base_query.filter(is_alert_expr).count()

        if only_alerts:
            base_query = base_query.filter(is_alert_expr)

        if only_with_comments:
            base_query = base_query.filter(rating_comments_expr > 0)

        if safe_sort == "worst":
            ordered_query = base_query.order_by(
                case((is_alert_expr, 0), else_=1).asc(),
                case((cnt_expr > 0, 0), else_=1).asc(),
                avg_expr.asc(),
                desc(open_reports_expr),
                Lesson.id.asc(),
            )
        elif safe_sort == "most_rated":
            ordered_query = base_query.order_by(
                desc(cnt_expr),
                desc(avg_expr),
                desc(completions_expr),
                Lesson.id.asc(),
            )
        elif safe_sort == "most_completed":
            ordered_query = base_query.order_by(
                desc(completions_expr),
                desc(weighted_expr),
                desc(cnt_expr),
                Lesson.id.asc(),
            )
        else:
            ordered_query = base_query.order_by(
                desc(weighted_expr),
                desc(cnt_expr),
                desc(completions_expr),
                Lesson.id.asc(),
            )

        total = ordered_query.count()
        total_pages = max(1, math.ceil(total / safe_limit))
        rows = ordered_query.offset((safe_page - 1) * safe_limit).limit(safe_limit).all()

        lesson_ids = [r.lesson_id for r in rows]
        recent_comments_map = _fetch_recent_rating_comments(db, lesson_ids)

        items = []
        for idx, row in enumerate(rows):
            avg_val = round(float(row.average_rating or 0.0), 2)
            total_r = int(row.total_ratings or 0)
            open_rep = int(row.open_reports_count or 0)
            is_alert = (total_r > 0 and avg_val < ALERT_RATING_THRESHOLD) or open_rep > 0

            items.append(
                {
                    "rank": (safe_page - 1) * safe_limit + idx + 1,
                    "lesson_id": row.lesson_id,
                    "lesson_title": row.lesson_title,
                    "module_id": row.module_id,
                    "module_title": row.module_title,
                    "course_id": row.course_id,
                    "course_title": row.course_title,
                    "average_rating": round(avg_val, 1),
                    "total_ratings": total_r,
                    "rating_comments_count": int(row.rating_comments_count or 0),
                    "weighted_score": round(float(row.weighted_score or 0.0), 2),
                    "completions_count": int(row.completions_count or 0),
                    "lesson_comments_count": int(row.lesson_comments_count or 0),
                    "total_reports_count": int(row.total_reports_count or 0),
                    "open_reports_count": open_rep,
                    "tutor_questions_count": int(row.tutor_questions_count or 0),
                    "tutor_likes_count": int(row.tutor_likes_count or 0),
                    "tutor_dislikes_count": int(row.tutor_dislikes_count or 0),
                    "is_alert": is_alert,
                    "recent_rating_comments": recent_comments_map.get(row.lesson_id, []),
                }
            )

        return {
            "items": items,
            "total": total,
            "page": safe_page,
            "limit": safe_limit,
            "total_pages": total_pages,
            "summary": {
                "global_avg_rating": round(raw_global_avg, 2),
                "total_ratings": total_global_ratings,
                "rated_lessons_count": rated_lessons_count,
                "alert_lessons_count": alert_lessons_count,
            },
        }
    except Exception as exc:
        logger.error("Erro ao calcular ranking de aulas (sort_by=%s, course_id=%s): %s", sort_by, course_id, exc)
        raise
