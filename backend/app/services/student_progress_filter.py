from datetime import datetime, timezone
from typing import List, Optional, Tuple
from app.schemas.student import StudentListItem


def get_target_progress_percent(student: StudentListItem, course_id: Optional[int] = None) -> int:
    """Retorna o progresso (%) no curso específico (se informado) ou o progresso geral do aluno."""
    if course_id is not None:
        for course in student.courses:
            if course.course_id == course_id:
                return int(course.progress_percent or 0)
        return 0
    return int(student.overall_progress_percent or 0)


def _to_utc_timestamp(dt: Optional[datetime]) -> float:
    """Converte datetime opcional para timestamp UTC seguro para ordenação."""
    if dt is None:
        return 0.0
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc).timestamp()
    return dt.timestamp()


def get_progress_sort_key(
    student: StudentListItem,
    course_id: Optional[int] = None,
) -> Tuple[int, float, int, int, float, int]:
    """
    Chave de ordenação para 'progress_desc' em camadas:
    1. Progresso exibido (%)
    2. Razão exata (aulas concluídas / total de aulas) para evitar empates por arredondamento
    3. Quantidade absoluta de aulas concluídas
    4. Pontos RPG acumulados
    5. Última atividade (aula ou último acesso)
    6. ID do aluno (desempate determinístico)
    """
    progress_pct = get_target_progress_percent(student, course_id)

    if course_id is not None:
        target_courses = [c for c in student.courses if c.course_id == course_id]
    else:
        target_courses = [c for c in student.courses if (c.item_type or "course") != "tool"]

    completed_sum = sum(int(c.completed_lessons or 0) for c in target_courses)
    total_lessons_sum = sum(int(c.total_lessons or 0) for c in target_courses)
    exact_ratio = (completed_sum / total_lessons_sum) if total_lessons_sum > 0 else 0.0

    activity_timestamps = [_to_utc_timestamp(student.last_seen_at)]
    for c in target_courses:
        activity_timestamps.append(_to_utc_timestamp(c.last_activity_at))
    latest_activity_ts = max(activity_timestamps) if activity_timestamps else 0.0

    return (
        progress_pct,
        exact_ratio,
        completed_sum,
        int(student.total_points or 0),
        latest_activity_ts,
        int(student.id or 0),
    )


def get_engagement_tier(progress_percent: int) -> str:
    """Classifica o engajamento: low (0-35%), medium (36-70%), high (71-100%)."""
    if progress_percent <= 35:
        return "low"
    if progress_percent <= 70:
        return "medium"
    return "high"


def filter_students_by_progress(
    items: List[StudentListItem],
    course_id: Optional[int] = None,
    engagement_level: Optional[str] = None,
    min_progress: Optional[int] = None,
    max_progress: Optional[int] = None,
    rpg_level: Optional[str] = None,
) -> List[StudentListItem]:
    """Filtra a lista de alunos por nível de engajamento, faixa percentual de progresso e/ou nível RPG."""
    normalized_level = engagement_level.strip().lower() if engagement_level else None
    valid_level = normalized_level if normalized_level in ("low", "medium", "high") else None

    raw_rpg = rpg_level.strip() if rpg_level else ""
    target_tier: Optional[str] = None
    target_level_num: Optional[int] = None
    if raw_rpg.lower().startswith("tier:"):
        target_tier = raw_rpg.split(":", 1)[1].strip().lower() or None
    elif raw_rpg.isdigit():
        parsed_lvl = int(raw_rpg)
        if 1 <= parsed_lvl <= 20:
            target_level_num = parsed_lvl

    if (
        valid_level is None
        and min_progress is None
        and max_progress is None
        and target_tier is None
        and target_level_num is None
    ):
        return items

    filtered: List[StudentListItem] = []
    for student in items:
        progress = get_target_progress_percent(student, course_id)
        if valid_level is not None and get_engagement_tier(progress) != valid_level:
            continue
        if min_progress is not None and progress < min_progress:
            continue
        if max_progress is not None and progress > max_progress:
            continue
        if target_tier is not None and (student.level_tier or "").strip().lower() != target_tier:
            continue
        if target_level_num is not None and int(student.level or 1) != target_level_num:
            continue
        filtered.append(student)

    return filtered
