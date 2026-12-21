"""Testes de regressão da carga horária de certificado nas tools MCP."""
import uuid

from app.core.database import SessionLocal
from app.models.course import Course, Lesson, Module
from app.services.certificate_workload import (
    build_certificate_mcp_payload,
    calculate_course_real_workload,
    format_seconds_to_human_workload,
)
from app.services.mcp_tier1_service import GetCourseDetailsInput, tool_get_course_details
from app.services.mcp_tier2_service import GetCourseCurriculumInput, tool_get_course_curriculum


def test_format_seconds_to_human_workload_boundaries():
    assert format_seconds_to_human_workload(0, fallback_hours=10) == (10, "10h")
    assert format_seconds_to_human_workload(35, fallback_hours=10) == (1, "35s")
    assert format_seconds_to_human_workload(2100, fallback_hours=10) == (1, "35 min")
    assert format_seconds_to_human_workload(7200, fallback_hours=10) == (2, "2h")
    assert format_seconds_to_human_workload(17640, fallback_hours=10) == (5, "4h 54min")


def test_mcp_returns_real_certificate_workload_instead_of_default_10():
    """Regressão: MCP não deve devolver default 10 quando há aulas com duração real."""
    db = SessionLocal()
    course = None
    try:
        suffix = uuid.uuid4().hex[:8]
        course = Course(
            title=f"Curso Teste Carga {suffix}",
            description="Valida carga horária real no certificado via MCP.",
            certificate_enabled=True,
            workload_hours=10,
            is_published=True,
        )
        db.add(course)
        db.commit()
        db.refresh(course)

        mod = Module(course_id=course.id, title="Módulo 1", order_index=1)
        db.add(mod)
        db.commit()
        db.refresh(mod)

        db.add_all([
            Lesson(module_id=mod.id, title="Aula 1", duration="02:30:00", order_index=1),
            Lesson(module_id=mod.id, title="Aula 2", duration="02:24:00", order_index=2),
        ])
        db.commit()

        # Consistência direta com o cálculo do certificado real
        real_hours, real_label = calculate_course_real_workload(course, db, fallback_hours=10)
        assert (real_hours, real_label) == (5, "4h 54min")

        expected_cert = {
            "enabled": True,
            "hours_on_certificate": 5,
            "workload_label": "4h 54min",
        }
        assert build_certificate_mcp_payload(course, db) == expected_cert

        details = tool_get_course_details(GetCourseDetailsInput(course_id=course.id), db)
        assert details["certificate"] == expected_cert

        curriculum = tool_get_course_curriculum(GetCourseCurriculumInput(course_id=course.id), db)
        assert curriculum["certificate"] == expected_cert
    finally:
        if course is not None:
            db.delete(course)
            db.commit()
        db.close()


def test_mcp_certificate_fallback_when_no_lesson_duration_and_disabled():
    db = SessionLocal()
    created = []
    try:
        suffix = uuid.uuid4().hex[:8]
        c_empty = Course(
            title=f"Curso Sem Duracao {suffix}",
            certificate_enabled=True,
            workload_hours=10,
            is_published=True,
        )
        c_disabled = Course(
            title=f"Curso Sem Cert {suffix}",
            certificate_enabled=False,
            workload_hours=10,
            is_published=True,
        )
        db.add_all([c_empty, c_disabled])
        db.commit()
        db.refresh(c_empty)
        db.refresh(c_disabled)
        created.extend([c_empty, c_disabled])

        assert build_certificate_mcp_payload(c_empty, db) == {
            "enabled": True,
            "hours_on_certificate": 10,
            "workload_label": "10h",
        }
        assert build_certificate_mcp_payload(c_disabled, db) == {"enabled": False}
    finally:
        for c in created:
            db.delete(c)
        if created:
            db.commit()
        db.close()
