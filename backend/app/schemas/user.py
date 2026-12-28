import re
from pydantic import BaseModel, EmailStr, ConfigDict, field_validator, Field
from typing import Optional, Literal, List, Union
from datetime import datetime, date

class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(..., max_length=256)

class Token(BaseModel):
    access_token: str
    token_type: str
    user: "UserResponse"

class CourseAccessItem(BaseModel):
    course_id: int
    access_duration: Optional[str] = "lifetime"
    expires_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

class UserResponse(BaseModel):
    id: int
    email: str
    name: str
    role: str
    is_internal_student: Optional[bool] = False
    is_active: bool
    phone: Optional[str] = None
    birth_date: Optional[date] = None
    avatar_url: Optional[str] = None
    playback_rate: Optional[float] = 1.0
    autoplay_enabled: Optional[bool] = True
    created_at: datetime
    first_login_at: Optional[datetime] = None
    last_login_at: Optional[datetime] = None
    last_seen_at: Optional[datetime] = None
    is_online: Optional[bool] = False
    login_count: Optional[int] = 0
    is_login_locked: Optional[bool] = False
    locked_until: Optional[datetime] = None
    lockout_remaining_minutes: Optional[int] = 0
    failed_login_attempts: Optional[int] = 0
    course_ids: Optional[List[int]] = []
    course_access: Optional[List[CourseAccessItem]] = []
    blocked_course_ids: Optional[List[int]] = []

    model_config = ConfigDict(from_attributes=True)

class UserUpdate(BaseModel):
    role: Literal["admin", "user", "aluno", "aluno_interno"]
    is_internal_student: Optional[bool] = None
    name: Optional[str] = Field(None, max_length=150)
    email: Optional[EmailStr] = None
    phone: Optional[str] = Field(None, max_length=30)
    birth_date: Optional[Union[date, str]] = None
    course_ids: Optional[List[int]] = None
    course_access: Optional[List[CourseAccessItem]] = None
    blocked_course_ids: Optional[List[int]] = None

def validate_password_strength_func(v: str) -> str:
    if len(v) < 12:
        raise ValueError("A senha deve ter no mínimo 12 caracteres.")
    if not re.search(r"[A-Z]", v):
        raise ValueError("A senha deve conter ao menos 1 letra maiúscula.")
    if not re.search(r"[a-z]", v):
        raise ValueError("A senha deve conter ao menos 1 letra minúscula.")
    if not re.search(r"\d", v):
        raise ValueError("A senha deve conter ao menos 1 número.")
    if not re.search(r"[!@#$%^&*(),.?\":{}|<>_\-+=\[\]\\/`~]", v):
        raise ValueError("A senha deve conter ao menos 1 caractere especial.")
    return v

class UserManualCreate(BaseModel):
    name: str
    email: EmailStr
    password: str
    phone: Optional[str] = None
    birth_date: Optional[Union[date, str]] = None
    role: Literal["admin", "aluno", "aluno_interno"] = "aluno"
    is_internal_student: Optional[bool] = None
    course_ids: Optional[List[int]] = None
    course_access: Optional[List[CourseAccessItem]] = None

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        return validate_password_strength_func(v)

class PublicRegisterRequest(BaseModel):
    name: str = Field(..., max_length=150)
    email: EmailStr
    password: str = Field(..., max_length=256)
    phone: Optional[str] = Field(None, max_length=30)

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        cleaned = v.strip() if v else ""
        if len(cleaned) < 2:
            raise ValueError("O nome deve ter no mínimo 2 caracteres.")
        return cleaned

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        return validate_password_strength_func(v)

class BulkDeleteRequest(BaseModel):
    ids: List[int]

class InviteCreate(BaseModel):
    role: Literal["admin", "user", "aluno"]
    duration_hours: Optional[int] = 24  # 0 ou None = indefinido (não expira)
    course_ids: Optional[List[int]] = None
    course_access: Optional[List[CourseAccessItem]] = None
    max_uses: Optional[int] = 1  # 1 = uso único, 0 ou None = ilimitado, N > 1 = coletivo limitado
    allow_existing_users: Optional[bool] = False

class InviteResponse(BaseModel):
    id: int
    token: str
    role: str
    expires_at: Optional[datetime] = None
    is_used: bool
    created_at: datetime
    invite_url: Optional[str] = None
    is_expired: Optional[bool] = False
    time_remaining: Optional[str] = None
    used_by_email: Optional[str] = None
    allowed_course_ids: Optional[List[int]] = None
    course_access: Optional[List[CourseAccessItem]] = []
    max_uses: Optional[int] = 1
    uses_count: int = 0
    allow_existing_users: bool = False
    playback_rate: Optional[float] = 1.0
    autoplay_enabled: Optional[bool] = True

    model_config = ConfigDict(from_attributes=True)

    @field_validator("allowed_course_ids", mode="before")
    @classmethod
    def parse_allowed_courses(cls, v):
        if isinstance(v, str):
            try:
                import json
                parsed = json.loads(v)
            except Exception:
                return []
        else:
            parsed = v
        if isinstance(parsed, list):
            result = []
            for item in parsed:
                if isinstance(item, dict) and "course_id" in item:
                    result.append(int(item["course_id"]))
                elif isinstance(item, int):
                    result.append(item)
            return result
        return []

class InviteValidateResponse(BaseModel):
    valid: bool
    role: Optional[str] = None
    detail: Optional[str] = None
    already_used: Optional[bool] = False
    used_by_email: Optional[str] = None
    is_expired: Optional[bool] = False
    max_uses: Optional[int] = 1
    uses_count: int = 0
    allow_existing_users: bool = False
    is_collective: bool = False


class ClaimInviteRequest(BaseModel):
    token: str = Field(..., min_length=1, max_length=255)


class ClaimInviteResponse(BaseModel):
    claimed: bool = True
    already_claimed: bool = False
    course_ids: List[int] = []
    message: str

class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class UserProfileUpdate(BaseModel):
    name: Optional[str] = Field(None, max_length=150)
    email: Optional[EmailStr] = None
    phone: Optional[str] = Field(None, max_length=30)
    birth_date: Optional[date] = None
    avatar_url: Optional[str] = Field(None, max_length=2048)
    playback_rate: Optional[float] = None
    autoplay_enabled: Optional[bool] = None
    password: Optional[str] = Field(None, max_length=256)

    @field_validator("birth_date", mode="before")
    @classmethod
    def parse_opt_birth_date(cls, v):
        if v == "" or v is None:
            return None
        return v

    @field_validator("password")
    @classmethod
    def validate_opt_password(cls, v: Optional[str]) -> Optional[str]:
        if v:
            return validate_password_strength_func(v)
        return v

class RegisterWithInvite(BaseModel):
    token: str = Field(..., max_length=256)
    name: str = Field(..., max_length=150)
    email: EmailStr
    phone: str = Field(..., max_length=30)
    password: str = Field(..., max_length=256)
    password_confirm: Optional[str] = Field(None, max_length=256)

    @field_validator("phone")
    def validate_phone(cls, v: str) -> str:
        cleaned = v.strip() if v else ""
        if len(cleaned) < 6:
            raise ValueError("O número de WhatsApp / Telefone é obrigatório.")
        return cleaned

    @field_validator("password")
    def validate_password_strength(cls, v: str) -> str:
        return validate_password_strength_func(v)

class RegisterInitiateResponse(BaseModel):
    message: str
    email: str
    requires_verification: bool = True

class VerifyCodeRequest(BaseModel):
    email: EmailStr
    code: str = Field(..., max_length=32)

class VerifyLinkRequest(BaseModel):
    token: str = Field(..., max_length=256)

class ResendCodeRequest(BaseModel):
    email: EmailStr
    invite_token: Optional[str] = None


class PasswordResetRequestResponse(BaseModel):
    reset_url: str
    token: str
    expires_at: datetime
    user_email: str
    user_name: str

class PasswordResetConfirm(BaseModel):
    token: str = Field(..., max_length=256)
    password: str = Field(..., max_length=256)
    password_confirm: Optional[str] = Field(None, max_length=256)

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        return validate_password_strength_func(v)

class PasswordResetValidateResponse(BaseModel):
    valid: bool
    email: Optional[str] = None
    name: Optional[str] = None
    detail: Optional[str] = None
    already_used: bool = False
    is_expired: bool = False

class UserPlaybackRateUpdate(BaseModel):
    playback_rate: float


class PaginatedUsersResponse(BaseModel):
    items: List[UserResponse]
    total: int
    page: int
    limit: int
    total_pages: int
    locked_count: int = 0


class PaginatedInvitesResponse(BaseModel):
    items: List[InviteResponse]
    total: int
    page: int
    limit: int
    total_pages: int
