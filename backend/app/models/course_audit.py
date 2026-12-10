from datetime import datetime, timezone
from sqlalchemy import Column, DateTime, Float, ForeignKey, Index, Integer, String, Text

from app.core.database import Base


def utc_now():
    return datetime.now(timezone.utc)


class CourseHealthAudit(Base):
    """Registra execuções de auditoria de integridade e velocidade dos cursos."""

    __tablename__ = "course_health_audits"
    __table_args__ = (
        Index("ix_course_health_audits_created_id", "created_at", "id"),
    )

    id = Column(Integer, primary_key=True, index=True)
    trigger_type = Column(String(20), nullable=False, default="manual", index=True)  # 'manual' | 'scheduled'
    scope = Column(String(20), nullable=False, default="all")  # 'all' | 'single'
    target_course_id = Column(Integer, nullable=True, index=True)
    target_course_title = Column(String(255), nullable=True)
    triggered_by_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    status = Column(String(20), nullable=False, default="ok", index=True)  # 'ok' | 'warning' | 'critical'

    total_courses = Column(Integer, nullable=False, default=0)
    total_lessons = Column(Integer, nullable=False, default=0)
    healthy_lessons = Column(Integer, nullable=False, default=0)
    warning_count = Column(Integer, nullable=False, default=0)
    error_count = Column(Integer, nullable=False, default=0)

    duration_ms = Column(Float, nullable=False, default=0.0)
    avg_db_query_ms = Column(Float, nullable=False, default=0.0)
    max_db_query_ms = Column(Float, nullable=False, default=0.0)
    total_sql_queries = Column(Integer, nullable=False, default=0)

    issues_json = Column(Text, nullable=True)
    perf_metrics_json = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utc_now, nullable=False, index=True)
