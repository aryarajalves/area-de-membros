"""
Camada de Negócio e Schemas das Ferramentas MCP (Model Context Protocol) — Tier 1.
Expõe operações de consulta de cursos, busca de alunos, criação de conta/convite,
concessão/revogação incremental de cursos e geração de link de redefinição de senha.
"""
import json
import secrets
import unicodedata
from datetime import date, datetime, timedelta, timezone
from math import ceil
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logger import logger
from app.core.security import get_password_hash
from app.models.course import Course, Lesson, Module, UserCourse
from app.models.user import Invite, PasswordResetToken, User
from app.schemas.user import validate_password_strength_func
from app.services.course_access import notify_user_course_access_updated
from app.services.course_access_utils import (
    ACCESS_DURATION_DAYS,
    ACCESS_DURATION_HOURS,
    calculate_course_expiration,
)
from app.services.course_bundle_service import (
    get_all_bundles_map,
    get_bundled_courses_data,
    grant_bundle_access_for_user,
    is_user_course_active,
)

VALID_DURATIONS_SET = (
    set(ACCESS_DURATION_DAYS.keys())
    | set(ACCESS_DURATION_HOURS.keys())
)


def _validate_access_duration(value: Optional[str]) -> str:
    """Valida se a duração de acesso informada é suportada pelo sistema."""
    dur = (value or "lifetime").strip()
    if dur in VALID_DURATIONS_SET:
        return dur
    if dur.startswith("custom:"):
        import re
        if re.match(r"^custom:(?:(\d+)d)?(?:_)?(?:(\d+)h)?$", dur):
            return dur
    raise ValueError(
        f"Duração de acesso inválida: '{dur}'. Use 'lifetime', '1_day'..'7_days', "
        "'1_month', '3_months', '6_months', '1_year', '2_years', '3_years', "
        "'1_hour'..'12_hours' ou 'custom:Xd_Yh'."
    )


def _build_full_url(relative_path: str) -> str:
    """Monta a URL absoluta usando FRONTEND_URL quando configurada."""
    base = (settings.FRONTEND_URL or "").strip().rstrip("/")
    if not base:
        return relative_path
    return f"{base}{relative_path}"


def _generate_strong_random_password() -> str:
    """Gera senha aleatória forte (16+ chars) atendendo aos requisitos do sistema."""
    upper = "ABCDEFGHJKLMNPQRSTUVWXYZ"
    lower = "abcdefghijkmnopqrstuvwxyz"
    digits = "23456789"
    symbols = "!@#$%&*-_+="
    all_chars = upper + lower + digits + symbols
    chars = [
        secrets.choice(upper),
        secrets.choice(lower),
        secrets.choice(digits),
        secrets.choice(symbols),
    ] + [secrets.choice(all_chars) for _ in range(14)]
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)


def _validate_courses_exist(db: Session, course_ids: List[int]) -> None:
    """Garante que todos os IDs de curso/ferramenta informados existem no banco."""
    if not course_ids:
        return
    unique_ids = list(set(course_ids))
    existing = {
        row[0]
        for row in db.query(Course.id).filter(Course.id.in_(unique_ids)).all()
    }
    missing = sorted(set(unique_ids) - existing)
    if missing:
        raise ValueError(f"Curso(s) não encontrado(s) com ID(s): {missing}.")


def _resolve_student(
    db: Session,
    student_id: Optional[int],
    student_email: Optional[str],
) -> User:
    """Localiza um aluno por ID ou e-mail e bloqueia alterações em admin/superadmin."""
    if student_id is None and not student_email:
        raise ValueError("Informe 'student_id' ou 'student_email'.")

    query = db.query(User)
    if student_id is not None:
        user = query.filter(User.id == student_id).first()
    else:
        user = query.filter(func.lower(User.email) == student_email.strip().lower()).first()

    if not user:
        raise ValueError("Aluno não encontrado.")
    if user.role != "aluno":
        raise ValueError(
            f"Operação permitida apenas para contas de aluno (perfil atual: '{user.role}')."
        )
    return user


def _serialize_student_courses(db: Session, user_id: int) -> List[Dict[str, Any]]:
    """Retorna a lista de cursos atribuídos ao aluno com status de expiração."""
    rows = (
        db.query(UserCourse, Course)
        .join(Course, Course.id == UserCourse.course_id)
        .filter(UserCourse.user_id == user_id)
        .order_by(Course.order_index.asc(), Course.id.desc())
        .all()
    )
    return [
        {
            "course_id": course.id,
            "course_title": course.title,
            "item_type": course.item_type or "course",
            "access_duration": uc.access_duration or "lifetime",
            "expires_at": uc.expires_at.isoformat() if uc.expires_at else None,
            "is_active": is_user_course_active(uc),
        }
        for uc, course in rows
    ]


# ==============================================================================
# Schemas Pydantic estritos das 8 Tools MCP Tier 1
# ==============================================================================

class McpCourseAccessInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    course_id: int = Field(..., ge=1)
    access_duration: str = Field(default="lifetime", max_length=40)

    @field_validator("access_duration")
    @classmethod
    def check_duration(cls, v: str) -> str:
        return _validate_access_duration(v)


class ListCoursesInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    page: int = Field(default=1, ge=1)
    limit: int = Field(default=20, ge=1, le=100)
    search: Optional[str] = Field(default=None, max_length=120)
    item_type: Optional[Literal["course", "tool"]] = None


class GetCourseDetailsInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    course_id: int = Field(..., ge=1)


class SearchStudentsInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    page: int = Field(default=1, ge=1)
    limit: int = Field(default=20, ge=1, le=100)
    search: Optional[str] = Field(default=None, max_length=120)
    course_id: Optional[int] = Field(default=None, ge=1)
    is_active: Optional[bool] = None


class CreateStudentInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr
    phone: Optional[str] = Field(default=None, max_length=30)
    birth_date: Optional[date] = None
    password: Optional[str] = Field(default=None, max_length=256)
    is_internal_student: bool = False
    ai_tutor_active: bool = False
    ai_tutor_duration: Optional[str] = Field(default=None, max_length=40)
    course_access: Optional[List[McpCourseAccessInput]] = None
    course_ids: Optional[List[int]] = None
    generate_reset_link: bool = True

    @field_validator("ai_tutor_duration")
    @classmethod
    def check_ai_tutor_duration(cls, v: Optional[str]) -> Optional[str]:
        if v is None or v == "":
            return None
        return _validate_access_duration(v)

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("O nome deve ter no mínimo 2 caracteres.")
        return cleaned

    @field_validator("password")
    @classmethod
    def check_password(cls, v: Optional[str]) -> Optional[str]:
        if v is None or v == "":
            return None
        return validate_password_strength_func(v.strip())


class CreateInviteLinkInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    duration_hours: Optional[int] = Field(default=24, ge=0, le=8760)
    course_access: Optional[List[McpCourseAccessInput]] = None
    course_ids: Optional[List[int]] = None


class GrantStudentCoursesInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    student_id: Optional[int] = Field(default=None, ge=1)
    student_email: Optional[EmailStr] = None
    course_access: List[McpCourseAccessInput] = Field(..., min_length=1, max_length=100)


class RevokeStudentCoursesInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    student_id: Optional[int] = Field(default=None, ge=1)
    student_email: Optional[EmailStr] = None
    course_ids: List[int] = Field(..., min_length=1, max_length=100)


class GeneratePasswordResetLinkInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    student_id: Optional[int] = Field(default=None, ge=1)
    student_email: Optional[EmailStr] = None


class SetStudentAiTutorInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    student_id: Optional[int] = Field(default=None, ge=1)
    student_email: Optional[EmailStr] = None
    ai_tutor_active: bool = True
    duration: Optional[str] = Field(default=None, max_length=40)
    extend_from_current: bool = True
    expires_at: Optional[str] = Field(default=None, max_length=64)
    custom_monthly_limit: Optional[int] = Field(default=None, ge=-1, le=100000)

    @field_validator("duration")
    @classmethod
    def check_duration(cls, v: Optional[str]) -> Optional[str]:
        if v is None or v == "":
            return None
        return _validate_access_duration(v)


# ==============================================================================
# Implementação das 8 Tools MCP Tier 1
# ==============================================================================

def _normalize_search_text(text: Optional[str]) -> str:
    """Remove acentos e normaliza texto para busca accent-insensitive."""
    if not text:
        return ""
    decomposed = unicodedata.normalize("NFKD", str(text))
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return stripped.lower().strip()


def tool_list_courses(args: ListCoursesInput, db: Session) -> Dict[str, Any]:
    query = db.query(Course)
    if args.item_type:
        query = query.filter(Course.item_type == args.item_type)

    ordered_query = query.order_by(Course.order_index.asc(), Course.id.desc())
    if args.search and args.search.strip():
        norm_term = _normalize_search_text(args.search)
        all_candidates = ordered_query.all()
        filtered = [
            c
            for c in all_candidates
            if norm_term in _normalize_search_text(c.title)
            or norm_term in _normalize_search_text(c.description)
        ]
        total = len(filtered)
        total_pages = max(1, ceil(total / args.limit)) if total > 0 else 1
        offset = (args.page - 1) * args.limit
        courses = filtered[offset : offset + args.limit]
    else:
        total = ordered_query.count()
        total_pages = max(1, ceil(total / args.limit)) if total > 0 else 1
        offset = (args.page - 1) * args.limit
        courses = ordered_query.offset(offset).limit(args.limit).all()
    bundles_map = get_all_bundles_map(db, [c.id for c in courses])

    items = [
        {
            "id": c.id,
            "title": c.title,
            "description": c.description,
            "item_type": c.item_type or "course",
            "tool_url": c.tool_url,
            "sales_page_url": c.sales_page_url,
            "order_index": c.order_index or 0,
            "is_published": bool(c.is_published),
            "bundled_courses": bundles_map.get(c.id, []),
        }
        for c in courses
    ]
    return {
        "items": items,
        "total": total,
        "page": args.page,
        "limit": args.limit,
        "total_pages": total_pages,
    }


def tool_get_course_details(args: GetCourseDetailsInput, db: Session) -> Dict[str, Any]:
    course = db.query(Course).filter(Course.id == args.course_id).first()
    if not course:
        raise ValueError(f"Curso ID {args.course_id} não encontrado.")

    modules = (
        db.query(Module)
        .filter(Module.course_id == course.id)
        .order_by(Module.order_index.asc(), Module.id.asc())
        .all()
    )
    lesson_counts_rows = (
        db.query(Lesson.module_id, func.count(Lesson.id))
        .join(Module, Module.id == Lesson.module_id)
        .filter(Module.course_id == course.id)
        .group_by(Lesson.module_id)
        .all()
    )
    lesson_count_map = {mod_id: int(cnt) for mod_id, cnt in lesson_counts_rows}

    return {
        "id": course.id,
        "title": course.title,
        "description": course.description,
        "item_type": course.item_type or "course",
        "tool_url": course.tool_url,
        "sales_page_url": course.sales_page_url,
        "certificate": (
            {"enabled": True, "hours_on_certificate": course.workload_hours}
            if bool(course.certificate_enabled)
            else {"enabled": False}
        ),
        "instructor_name": course.instructor_name,
        "is_published": bool(course.is_published),
        "bundled_courses": get_bundled_courses_data(db, course.id),
        "modules": [
            {
                "id": m.id,
                "title": m.title,
                "description": m.description,
                "order_index": m.order_index or 0,
                "lessons_count": lesson_count_map.get(m.id, 0),
            }
            for m in modules
        ],
    }


def tool_search_students(args: SearchStudentsInput, db: Session) -> Dict[str, Any]:
    query = db.query(User).filter(User.role == "aluno")

    if args.is_active is not None:
        query = query.filter(User.is_active == args.is_active)

    if args.search and args.search.strip():
        term = f"%{args.search.strip()}%"
        query = query.filter(
            or_(
                User.name.ilike(term),
                User.email.ilike(term),
                User.phone.ilike(term),
            )
        )

    if args.course_id is not None:
        query = query.filter(
            User.id.in_(
                db.query(UserCourse.user_id).filter(UserCourse.course_id == args.course_id)
            )
        )

    total = query.count()
    total_pages = max(1, ceil(total / args.limit)) if total > 0 else 1
    offset = (args.page - 1) * args.limit

    students = (
        query.order_by(User.id.desc())
        .offset(offset)
        .limit(args.limit)
        .all()
    )

    student_ids = [s.id for s in students]
    courses_by_student: Dict[int, List[Dict[str, Any]]] = {sid: [] for sid in student_ids}
    if student_ids:
        uc_rows = (
            db.query(UserCourse, Course)
            .join(Course, Course.id == UserCourse.course_id)
            .filter(UserCourse.user_id.in_(student_ids))
            .order_by(Course.order_index.asc(), Course.id.desc())
            .all()
        )
        for uc, course in uc_rows:
            courses_by_student[uc.user_id].append({
                "course_id": course.id,
                "course_title": course.title,
                "item_type": course.item_type or "course",
                "access_duration": uc.access_duration or "lifetime",
                "expires_at": uc.expires_at.isoformat() if uc.expires_at else None,
                "is_active": is_user_course_active(uc),
            })

    items = [
        {
            "id": s.id,
            "name": s.name,
            "email": s.email,
            "phone": s.phone,
            "birth_date": s.birth_date.isoformat() if s.birth_date else None,
            "is_active": bool(s.is_active),
            "is_internal_student": bool(s.is_internal_student),
            "ai_tutor_active": bool(s.ai_tutor_active),
            "ai_tutor_expires_at": s.ai_tutor_expires_at.isoformat() if s.ai_tutor_expires_at else None,
            "created_at": s.created_at.isoformat() if s.created_at else None,
            "last_login_at": s.last_login_at.isoformat() if s.last_login_at else None,
            "courses": courses_by_student.get(s.id, []),
        }
        for s in students
    ]
    return {
        "items": items,
        "total": total,
        "page": args.page,
        "limit": args.limit,
        "total_pages": total_pages,
    }


def tool_create_student(args: CreateStudentInput, db: Session) -> Dict[str, Any]:
    normalized_email = args.email.strip().lower()
    existing = db.query(User).filter(func.lower(User.email) == normalized_email).first()
    if existing:
        raise ValueError(f"Já existe uma conta cadastrada com o e-mail '{normalized_email}'.")

    access_items: List[McpCourseAccessInput] = []
    if args.course_access is not None:
        access_items = args.course_access
    elif args.course_ids is not None:
        access_items = [
            McpCourseAccessInput(course_id=cid, access_duration="lifetime")
            for cid in args.course_ids
        ]

    _validate_courses_exist(db, [item.course_id for item in access_items])

    password_auto_generated = args.password is None
    raw_password = args.password if args.password is not None else _generate_strong_random_password()
    hashed_pwd = get_password_hash(raw_password)

    now = datetime.now(timezone.utc)
    ai_tutor_exp = None
    if args.ai_tutor_active:
        ai_tutor_exp = calculate_course_expiration(args.ai_tutor_duration or "lifetime", now)

    new_user = User(
        email=normalized_email,
        name=args.name,
        phone=args.phone.strip() if args.phone else None,
        birth_date=args.birth_date,
        hashed_password=hashed_pwd,
        role="aluno",
        is_internal_student=bool(args.is_internal_student),
        is_active=True,
        ai_tutor_active=bool(args.ai_tutor_active),
        ai_tutor_expires_at=ai_tutor_exp,
    )
    db.add(new_user)
    db.flush()

    seen_cids = set()
    for item in access_items:
        if item.course_id in seen_cids:
            continue
        seen_cids.add(item.course_id)
        exp = calculate_course_expiration(item.access_duration, now)
        db.add(UserCourse(
            user_id=new_user.id,
            course_id=item.course_id,
            access_duration=item.access_duration,
            expires_at=exp,
        ))

    if seen_cids:
        grant_bundle_access_for_user(db, new_user.id, list(seen_cids))

    reset_url = None
    reset_expires_at = None
    if args.generate_reset_link:
        reset_token = secrets.token_urlsafe(32)
        reset_expires_at = now + timedelta(hours=24)
        db.add(PasswordResetToken(
            user_id=new_user.id,
            token=reset_token,
            expires_at=reset_expires_at,
            is_used=False,
        ))
        reset_url = f"/reset-password?token={reset_token}"

    db.commit()
    db.refresh(new_user)

    try:
        from app.services.funnel_service import dispatch_student_created_funnels
        dispatch_student_created_funnels(db, new_user.id)
    except Exception as fn_err:
        logger.error(f"[MCP] Falha ao acionar funis de criação para aluno #{new_user.id}: {fn_err}")

    return {
        "student": {
            "id": new_user.id,
            "name": new_user.name,
            "email": new_user.email,
            "phone": new_user.phone,
            "birth_date": new_user.birth_date.isoformat() if new_user.birth_date else None,
            "role": new_user.role,
            "is_active": bool(new_user.is_active),
            "ai_tutor_active": bool(new_user.ai_tutor_active),
            "ai_tutor_expires_at": new_user.ai_tutor_expires_at.isoformat() if new_user.ai_tutor_expires_at else None,
        },
        "password_auto_generated": password_auto_generated,
        "generated_password": raw_password if password_auto_generated else None,
        "reset_password_url": reset_url,
        "full_reset_password_url": _build_full_url(reset_url) if reset_url else None,
        "reset_link_expires_at": reset_expires_at.isoformat() if reset_expires_at else None,
        "courses": _serialize_student_courses(db, new_user.id),
    }


def tool_create_invite_link(args: CreateInviteLinkInput, db: Session) -> Dict[str, Any]:
    access_items: List[Dict[str, Any]] = []
    course_ids_to_check: List[int] = []

    if args.course_access is not None:
        for item in args.course_access:
            access_items.append({
                "course_id": item.course_id,
                "access_duration": item.access_duration,
            })
            course_ids_to_check.append(item.course_id)
    elif args.course_ids is not None:
        for cid in args.course_ids:
            access_items.append({"course_id": cid, "access_duration": "lifetime"})
            course_ids_to_check.append(cid)

    _validate_courses_exist(db, course_ids_to_check)

    now = datetime.now(timezone.utc)
    expires_at = None
    if args.duration_hours and args.duration_hours > 0:
        expires_at = now + timedelta(hours=args.duration_hours)

    token = secrets.token_urlsafe(32)
    invite = Invite(
        token=token,
        role="aluno",
        expires_at=expires_at,
        is_used=False,
        allowed_course_ids=json.dumps(access_items) if access_items else None,
    )
    db.add(invite)
    db.commit()
    db.refresh(invite)

    invite_url = f"/register?token={token}"
    return {
        "invite_id": invite.id,
        "token": token,
        "role": invite.role,
        "invite_url": invite_url,
        "full_invite_url": _build_full_url(invite_url),
        "expires_at": expires_at.isoformat() if expires_at else None,
        "course_access": access_items,
    }


def tool_grant_student_courses(args: GrantStudentCoursesInput, db: Session) -> Dict[str, Any]:
    student = _resolve_student(db, args.student_id, str(args.student_email) if args.student_email else None)
    _validate_courses_exist(db, [item.course_id for item in args.course_access])

    now = datetime.now(timezone.utc)
    existing_ucs = db.query(UserCourse).filter(UserCourse.user_id == student.id).all()
    existing_map = {uc.course_id: uc for uc in existing_ucs}

    granted_ids: List[int] = []
    for item in args.course_access:
        exp = calculate_course_expiration(item.access_duration, now)
        if item.course_id in existing_map:
            uc = existing_map[item.course_id]
            uc.access_duration = item.access_duration
            uc.expires_at = exp
        else:
            db.add(UserCourse(
                user_id=student.id,
                course_id=item.course_id,
                access_duration=item.access_duration,
                expires_at=exp,
            ))
        granted_ids.append(item.course_id)

    db.flush()
    grant_bundle_access_for_user(db, student.id, list(set(granted_ids)))
    db.commit()

    updated_courses = _serialize_student_courses(db, student.id)
    notify_user_course_access_updated(student.id, [c["course_id"] for c in updated_courses])

    return {
        "student_id": student.id,
        "student_email": student.email,
        "granted_course_ids": list(dict.fromkeys(granted_ids)),
        "courses": updated_courses,
    }


def tool_revoke_student_courses(args: RevokeStudentCoursesInput, db: Session) -> Dict[str, Any]:
    student = _resolve_student(db, args.student_id, str(args.student_email) if args.student_email else None)
    target_ids = list(dict.fromkeys(args.course_ids))

    deleted_count = (
        db.query(UserCourse)
        .filter(UserCourse.user_id == student.id, UserCourse.course_id.in_(target_ids))
        .delete(synchronize_session=False)
    )
    db.commit()

    remaining_courses = _serialize_student_courses(db, student.id)
    notify_user_course_access_updated(student.id, [c["course_id"] for c in remaining_courses])

    return {
        "student_id": student.id,
        "student_email": student.email,
        "revoked_count": int(deleted_count),
        "courses": remaining_courses,
    }


def tool_generate_password_reset_link(
    args: GeneratePasswordResetLinkInput,
    db: Session,
) -> Dict[str, Any]:
    student = _resolve_student(db, args.student_id, str(args.student_email) if args.student_email else None)
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(hours=24)
    token = secrets.token_urlsafe(32)

    db.add(PasswordResetToken(
        user_id=student.id,
        token=token,
        expires_at=expires_at,
        is_used=False,
    ))
    db.commit()

    reset_url = f"/reset-password?token={token}"
    return {
        "user_id": student.id,
        "user_email": student.email,
        "user_name": student.name,
        "token": token,
        "reset_url": reset_url,
        "full_reset_url": _build_full_url(reset_url),
        "expires_at": expires_at.isoformat(),
    }


def tool_set_student_ai_tutor(args: SetStudentAiTutorInput, db: Session) -> Dict[str, Any]:
    student = _resolve_student(
        db, args.student_id, str(args.student_email) if args.student_email else None
    )
    now = datetime.now(timezone.utc)
    student.ai_tutor_active = args.ai_tutor_active

    if args.expires_at is not None:
        if args.expires_at.strip():
            try:
                parsed_dt = datetime.fromisoformat(args.expires_at.strip().replace("Z", "+00:00"))
                if parsed_dt.tzinfo is None:
                    parsed_dt = parsed_dt.replace(tzinfo=timezone.utc)
                student.ai_tutor_expires_at = parsed_dt
            except Exception:
                raise ValueError("Formato de 'expires_at' inválido. Use ISO 8601 (ex: 2026-12-31T23:59:59Z).")
        else:
            student.ai_tutor_expires_at = None
    elif args.duration is not None:
        base_time = now
        if args.extend_from_current and student.ai_tutor_expires_at:
            current_exp = student.ai_tutor_expires_at
            if current_exp.tzinfo is None:
                current_exp = current_exp.replace(tzinfo=timezone.utc)
            if current_exp > now:
                base_time = current_exp
        student.ai_tutor_expires_at = calculate_course_expiration(args.duration, base_time)

    if args.custom_monthly_limit is not None:
        student.ai_tutor_custom_monthly_limit = args.custom_monthly_limit

    db.commit()
    db.refresh(student)

    return {
        "student_id": student.id,
        "student_email": student.email,
        "ai_tutor_active": bool(student.ai_tutor_active),
        "ai_tutor_expires_at": (
            student.ai_tutor_expires_at.isoformat() if student.ai_tutor_expires_at else None
        ),
        "ai_tutor_custom_monthly_limit": student.ai_tutor_custom_monthly_limit,
    }


# ==============================================================================
# Registro e Dispatcher das Tools MCP
# ==============================================================================

_TOOL_REGISTRY = {
    "list_courses": (ListCoursesInput, tool_list_courses),
    "get_course_details": (GetCourseDetailsInput, tool_get_course_details),
    "search_students": (SearchStudentsInput, tool_search_students),
    "create_student": (CreateStudentInput, tool_create_student),
    "create_invite_link": (CreateInviteLinkInput, tool_create_invite_link),
    "grant_student_courses": (GrantStudentCoursesInput, tool_grant_student_courses),
    "revoke_student_courses": (RevokeStudentCoursesInput, tool_revoke_student_courses),
    "generate_password_reset_link": (
        GeneratePasswordResetLinkInput,
        tool_generate_password_reset_link,
    ),
    "set_student_ai_tutor": (SetStudentAiTutorInput, tool_set_student_ai_tutor),
}

MCP_TIER1_TOOLS_METADATA: List[Dict[str, Any]] = [
    {
        "name": "list_courses",
        "description": "Lista cursos, ferramentas externas e combos disponíveis na plataforma com paginação e filtro opcional.",
        "inputSchema": ListCoursesInput.model_json_schema(),
        "annotations": {"readOnlyHint": True, "destructiveHint": False},
    },
    {
        "name": "get_course_details",
        "description": "Obtém detalhes completos de um curso ou ferramenta, incluindo módulos, contagem de aulas e itens do combo.",
        "inputSchema": GetCourseDetailsInput.model_json_schema(),
        "annotations": {"readOnlyHint": True, "destructiveHint": False},
    },
    {
        "name": "search_students",
        "description": "Busca alunos por nome, e-mail, telefone, curso ou status, retornando cursos ativos e vencimentos.",
        "inputSchema": SearchStudentsInput.model_json_schema(),
        "annotations": {"readOnlyHint": True, "destructiveHint": False},
    },
    {
        "name": "create_student",
        "description": "Cria uma nova conta de aluno já matriculada nos cursos informados (propaga combos e dispara funis). Se omitir a senha, gera uma automaticamente e cria link de redefinição.",
        "inputSchema": CreateStudentInput.model_json_schema(),
        "annotations": {"readOnlyHint": False, "destructiveHint": False},
    },
    {
        "name": "create_invite_link",
        "description": "Gera um link de convite de cadastro para aluno com os cursos e prazos de acesso pré-configurados.",
        "inputSchema": CreateInviteLinkInput.model_json_schema(),
        "annotations": {"readOnlyHint": False, "destructiveHint": False},
    },
    {
        "name": "grant_student_courses",
        "description": "Concede ou atualiza acesso a cursos específicos para um aluno existente de forma incremental, preservando os cursos que ele já possui.",
        "inputSchema": GrantStudentCoursesInput.model_json_schema(),
        "annotations": {"readOnlyHint": False, "destructiveHint": False},
    },
    {
        "name": "revoke_student_courses",
        "description": "Remove o acesso de cursos específicos de um aluno de forma incremental, preservando os demais cursos.",
        "inputSchema": RevokeStudentCoursesInput.model_json_schema(),
        "annotations": {"readOnlyHint": False, "destructiveHint": True},
    },
    {
        "name": "generate_password_reset_link",
        "description": "Gera um link seguro (válido por 24h) para o aluno definir ou redefinir sua senha.",
        "inputSchema": GeneratePasswordResetLinkInput.model_json_schema(),
        "annotations": {"readOnlyHint": False, "destructiveHint": False},
    },
    {
        "name": "set_student_ai_tutor",
        "description": "Ativa, renova ou desativa a assinatura do Tutor IA para um aluno existente, com suporte a prazo incremental (extend_from_current) e cota mensal customizada.",
        "inputSchema": SetStudentAiTutorInput.model_json_schema(),
        "annotations": {"readOnlyHint": False, "destructiveHint": False},
    },
]


def execute_mcp_tool(tool_name: str, arguments: Optional[Dict[str, Any]], db: Session) -> Dict[str, Any]:
    """Valida os argumentos pelo schema Pydantic e executa a tool solicitada."""
    entry = _TOOL_REGISTRY.get(tool_name)
    if not entry:
        raise ValueError(f"Ferramenta MCP desconhecida: '{tool_name}'.")

    schema_cls, handler = entry
    parsed_args = schema_cls.model_validate(arguments or {})
    return handler(parsed_args, db)
