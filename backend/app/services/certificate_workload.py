"""Utilitários compartilhados para cálculo da carga horária real exibida no certificado."""
import re
from typing import Optional, Tuple

from sqlalchemy.orm import Session

from app.models.course import Course, Lesson


def parse_lesson_duration_seconds(duration_str: Optional[str]) -> int:
    """Converte a string de duração de uma aula (ex: '02:31', '01:10:20', '20 min') para segundos."""
    if not duration_str:
        return 0
    trimmed = str(duration_str).strip().lower()
    if not trimmed:
        return 0

    if ":" in trimmed:
        try:
            parts = [int(p) if p.strip().isdigit() else 0 for p in trimmed.split(":")]
            if len(parts) == 3:
                return parts[0] * 3600 + parts[1] * 60 + parts[2]
            if len(parts) == 2:
                return parts[0] * 60 + parts[1]
        except Exception:
            return 0

    hm_match = re.match(r"^(?:(\d+)\s*h(?:oras?)?)?\s*(?:(\d+(?:\.\d+)?)\s*m(?:in(?:utos?)?)?)?$", trimmed)
    if hm_match and (hm_match.group(1) or hm_match.group(2)):
        hrs = int(hm_match.group(1) or 0)
        mins = float(hm_match.group(2) or 0)
        return int(round(hrs * 3600 + mins * 60))

    try:
        return int(round(float(trimmed) * 60))
    except Exception:
        return 0


def format_seconds_to_human_workload(total_seconds: int, fallback_hours: int = 10) -> Tuple[int, str]:
    """Retorna (horas_inteiras, label_formatada) ex: (2, '1h 40min') a partir do total de segundos das aulas."""
    if not total_seconds or total_seconds <= 0:
        hrs = fallback_hours or 10
        return hrs, f"{hrs}h"

    if total_seconds < 60:
        return 1, f"{int(round(total_seconds))}s"

    total_minutes = int(round(total_seconds / 60.0))
    hours = total_minutes // 60
    minutes = total_minutes % 60
    rounded_hours = max(1, int(round(total_seconds / 3600.0)))

    if hours > 0:
        if minutes == 0:
            return rounded_hours, f"{hours}h"
        return rounded_hours, f"{hours}h {minutes:02d}min"
    return 1, f"{max(1, minutes)} min"


def calculate_course_real_workload(
    course: Optional[Course],
    db: Session,
    fallback_hours: int = 10,
) -> Tuple[int, str]:
    """Soma a duração real de todas as aulas do curso para exibir a carga horária exata no certificado."""
    if not course:
        hrs = fallback_hours or 10
        return hrs, f"{hrs}h"

    module_ids = [m.id for m in (course.modules or [])]
    total_seconds = 0
    if module_ids:
        lessons = db.query(Lesson).filter(Lesson.module_id.in_(module_ids)).all()
        for lesson in lessons:
            total_seconds += parse_lesson_duration_seconds(getattr(lesson, "duration", None))

    fb = getattr(course, "workload_hours", None) or fallback_hours or 10
    return format_seconds_to_human_workload(total_seconds, fallback_hours=fb)


def build_certificate_mcp_payload(course: Course, db: Session) -> dict:
    """Monta o bloco 'certificate' para as tools MCP alinhado à carga horária real do certificado."""
    if not bool(course.certificate_enabled):
        return {"enabled": False}
    cert_hours, cert_label = calculate_course_real_workload(
        course,
        db,
        fallback_hours=getattr(course, "workload_hours", None) or 10,
    )
    return {
        "enabled": True,
        "hours_on_certificate": cert_hours,
        "workload_label": cert_label,
    }
