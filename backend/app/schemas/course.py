import json
from pydantic import BaseModel, ConfigDict, field_validator, Field
from typing import Optional, List, Dict
from datetime import datetime

# --- Schemas de Comentários de Aula (Lesson Comments) ---
class CommentCreate(BaseModel):
    content: str = Field(..., min_length=1, max_length=5000)
    parent_id: Optional[int] = None
    video_id: Optional[int] = None

class CommentUserResponse(BaseModel):
    id: int
    name: str
    email: str
    role: str
    avatar_url: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)

class CommentResponse(BaseModel):
    id: int
    lesson_id: int
    video_id: Optional[int] = None
    user_id: int
    parent_id: Optional[int] = None
    content: str
    likes_count: int = 0
    liked_by_me: bool = False
    created_at: datetime
    updated_at: datetime
    user: Optional[CommentUserResponse] = None
    replies: Optional[List["CommentResponse"]] = []

    model_config = ConfigDict(from_attributes=True)

CommentResponse.model_rebuild()

class CommentLikeToggleResponse(BaseModel):
    comment_id: int
    likes_count: int
    liked_by_me: bool
    liked: bool = False


class PaginatedLessonCommentsResponse(BaseModel):
    items: List[CommentResponse] = []
    total: int = 0
    page: int = 1
    limit: int = 20
    total_pages: int = 1



# --- Schemas de Vídeos Multilíngues (Lesson Videos) ---
class LessonVideoBase(BaseModel):
    language: str = "pt"
    language_label: str = "Português"
    title: Optional[str] = None
    description: Optional[str] = None
    video_url: str
    video_type: Optional[str] = "upload"
    order_index: Optional[int] = 0
    duration: Optional[str] = None

class LessonVideoCreate(LessonVideoBase):
    pass

class LessonVideoResponse(LessonVideoBase):
    id: int
    lesson_id: int
    is_transcribed: bool = False
    created_at: datetime

    @field_validator('video_url', mode='before')
    @classmethod
    def apply_video_cdn_url(cls, v):
        if isinstance(v, str) and v.strip():
            from app.services.cdn_service import resolve_video_cdn_url
            return resolve_video_cdn_url(v)
        return v

    model_config = ConfigDict(from_attributes=True)


# --- Schemas de Anexos / Materiais Complementares (Lesson Attachments) ---
class LessonAttachmentBase(BaseModel):
    title: str
    description: Optional[str] = None
    file_url: str
    file_type: Optional[str] = None
    file_size_bytes: Optional[int] = None

class LessonAttachmentCreate(LessonAttachmentBase):
    video_id: Optional[int] = None

class LessonAttachmentUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None

class LessonAttachmentResponse(LessonAttachmentBase):
    id: int
    lesson_id: int
    video_id: Optional[int] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# --- Schemas de Aulas (Lessons) ---
class LessonBase(BaseModel):
    title: str
    description: Optional[str] = None
    video_type: Optional[str] = "upload"  # 'upload', 'url', 'youtube', 'vimeo'
    video_url: Optional[str] = None
    thumbnail_url: Optional[str] = None
    duration: Optional[str] = None
    order_index: Optional[int] = 0
    availability_status: Optional[str] = "available"  # 'available', 'coming_soon'
    content_type: Optional[str] = "video"  # 'video', 'text', 'quiz'
    text_content: Optional[str] = None
    passing_score_pct: Optional[int] = 70
    release_type: Optional[str] = "immediate"
    release_days: Optional[int] = 0
    release_date: Optional[datetime] = None
    import_identifier: Optional[str] = None

class LessonCreate(LessonBase):
    videos: Optional[List[LessonVideoCreate]] = None
    attachments: Optional[List[LessonAttachmentCreate]] = None

class LessonUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    video_type: Optional[str] = None
    video_url: Optional[str] = None
    thumbnail_url: Optional[str] = None
    duration: Optional[str] = None
    order_index: Optional[int] = None
    availability_status: Optional[str] = None
    content_type: Optional[str] = None
    text_content: Optional[str] = None
    passing_score_pct: Optional[int] = None
    release_type: Optional[str] = None
    release_days: Optional[int] = None
    release_date: Optional[datetime] = None
    import_identifier: Optional[str] = None
    videos: Optional[List[LessonVideoCreate]] = None
    attachments: Optional[List[LessonAttachmentCreate]] = None

class LessonResponse(LessonBase):
    is_locked: Optional[bool] = False
    available_at: Optional[datetime] = None
    id: int
    module_id: int
    created_at: datetime
    updated_at: datetime
    videos: List[LessonVideoResponse] = []
    attachments: List[LessonAttachmentResponse] = []

    @field_validator('video_url', mode='before')
    @classmethod
    def apply_video_cdn_url(cls, v):
        if isinstance(v, str) and v.strip():
            from app.services.cdn_service import resolve_video_cdn_url
            return resolve_video_cdn_url(v)
        return v

    model_config = ConfigDict(from_attributes=True)


# --- Schemas de Módulos (Modules) ---
class ModuleBase(BaseModel):
    title: str
    description: Optional[str] = None
    image_url: Optional[str] = None
    order_index: Optional[int] = 0
    release_type: Optional[str] = 'immediate'  # 'immediate', 'days_after', 'specific_date'
    release_days: Optional[int] = 0
    release_date: Optional[datetime] = None
    required_tier: Optional[str] = None

class ModuleCreate(ModuleBase):
    pass

class ModuleUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    image_url: Optional[str] = None
    order_index: Optional[int] = None
    release_type: Optional[str] = None
    release_days: Optional[int] = None
    release_date: Optional[datetime] = None
    required_tier: Optional[str] = None

class ModuleResponse(ModuleBase):
    id: int
    course_id: int
    is_locked: Optional[bool] = False
    available_at: Optional[datetime] = None
    locked_reason: Optional[str] = None
    required_tier_color: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

class ModuleDetailResponse(ModuleResponse):
    lessons: List[LessonResponse] = []

    model_config = ConfigDict(from_attributes=True)


# --- Schemas de Cursos (Courses) ---
class CourseBundleItemResponse(BaseModel):
    id: int
    title: str
    item_type: Optional[str] = "course"
    thumbnail_url: Optional[str] = None
    tool_url: Optional[str] = None
    model_config = ConfigDict(from_attributes=True)

class CourseBase(BaseModel):
    title: str
    description: Optional[str] = None
    thumbnail_url: Optional[str] = None
    cover_image_url: Optional[str] = None
    cover_image_position: Optional[int] = 50
    bg_color: Optional[str] = "#090d16"
    is_published: bool = True
    is_free: Optional[bool] = False
    sales_page_url: Optional[str] = None
    order_index: Optional[int] = 0
    agentflow_kb_id: Optional[int] = None
    agentflow_kb_name: Optional[str] = None
    item_type: Optional[str] = "course"
    tool_url: Optional[str] = None
    bundle_title: Optional[str] = None
    watermark_enabled: Optional[bool] = True
    release_type: Optional[str] = "immediate"
    release_date: Optional[datetime] = None
    channel_release_type: Optional[str] = "immediate"
    channel_release_date: Optional[datetime] = None
    locked_channels: Optional[List[str]] = []
    bundled_course_ids: Optional[List[int]] = []

class CourseCreate(CourseBase):
    pass

class CourseUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    thumbnail_url: Optional[str] = None
    cover_image_url: Optional[str] = None
    cover_image_position: Optional[int] = None
    bg_color: Optional[str] = None
    is_published: Optional[bool] = None
    is_free: Optional[bool] = None
    sales_page_url: Optional[str] = None
    order_index: Optional[int] = None
    agentflow_kb_id: Optional[int] = None
    agentflow_kb_name: Optional[str] = None
    item_type: Optional[str] = None
    tool_url: Optional[str] = None
    bundle_title: Optional[str] = None
    watermark_enabled: Optional[bool] = None
    release_type: Optional[str] = None
    release_date: Optional[datetime] = None
    channel_release_type: Optional[str] = None
    channel_release_date: Optional[datetime] = None
    locked_channels: Optional[List[str]] = None
    bundled_course_ids: Optional[List[int]] = None

class CourseResponse(CourseBase):
    id: int
    has_access: Optional[bool] = True
    is_course_locked: Optional[bool] = False
    is_channel_locked: Optional[bool] = False
    bundled_items_count: Optional[int] = 0
    bundled_courses: Optional[List[CourseBundleItemResponse]] = []
    expires_at: Optional[datetime] = None
    access_duration: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

class CourseDetailResponse(CourseResponse):
    modules: List[ModuleDetailResponse] = []

    model_config = ConfigDict(from_attributes=True)


# --- Schemas de Interações da Aula (Progresso, Avaliações e Relato de Problemas) ---
class LessonProgressUpdate(BaseModel):
    is_completed: bool = True
    video_id: Optional[int] = None

class LessonProgressResponse(BaseModel):
    lesson_id: int
    user_id: int
    is_completed: bool
    completed_at: Optional[datetime] = None
    completed_video_ids: List[int] = []
    completed_parts_count: int = 0
    total_parts_count: int = 0
    lesson_progress_pct: int = 0
    xp_awarded: Optional[int] = 0
    module_xp_awarded: Optional[int] = 0
    course_xp_awarded: Optional[int] = 0

    model_config = ConfigDict(from_attributes=True)

class CourseProgressResponse(BaseModel):
    course_id: int
    completed_lesson_ids: List[int] = []
    lesson_parts_progress: Dict[int, List[int]] = {}

class LessonRatingUpdate(BaseModel):
    rating: int  # 0 a 5 (0 para remover avaliação)
    comment: Optional[str] = Field(None, max_length=1000)

class LessonRatingResponse(BaseModel):
    lesson_id: int
    user_rating: int = 0
    user_comment: Optional[str] = None
    average_rating: float = 0.0
    total_ratings: int = 0

class LessonReportCreate(BaseModel):
    issue_type: str = Field(..., min_length=1, max_length=50)  # 'video', 'audio', 'material', 'content', 'other'
    description: str = Field(..., min_length=1, max_length=5000)

class LessonReportUpdate(BaseModel):
    status: str  # 'open', 'resolved'

class LessonReportResponse(BaseModel):
    id: int
    lesson_id: int
    user_id: int
    issue_type: str
    description: str
    status: str
    created_at: datetime
    user_name: Optional[str] = None
    user_email: Optional[str] = None
    user_role: Optional[str] = None
    lesson_title: Optional[str] = None
    course_id: Optional[int] = None
    course_title: Optional[str] = None
    module_id: Optional[int] = None

    model_config = ConfigDict(from_attributes=True)

class LessonReportsCountResponse(BaseModel):
    pending_count: int = 0
    resolved_count: int = 0
    total_count: int = 0


class PaginatedLessonReportsResponse(BaseModel):
    items: List[LessonReportResponse] = []
    total: int = 0
    page: int = 1
    limit: int = 20
    total_pages: int = 1
    pending_count: int = 0
    resolved_count: int = 0
    total_reports: int = 0


# --- Schemas de Anotações Pessoais da Aula (Lesson Notes) ---
class LessonNoteCreate(BaseModel):
    content: str = Field(..., max_length=50000)
    video_id: Optional[int] = None

class LessonNoteUpdate(BaseModel):
    content: str = Field(..., max_length=50000)

class LessonNoteResponse(BaseModel):
    id: int
    lesson_id: int
    video_id: Optional[int] = None
    user_id: int
    content: str = ""
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class PaginatedLessonNotesResponse(BaseModel):
    items: List[LessonNoteResponse] = []
    total: int = 0
    page: int = 1
    limit: int = 20
    total_pages: int = 1


# --- Schemas de Configuração Global de Tema da Área de Membros ---
class PlatformThemeUpdate(BaseModel):
    bg_color: str = "#090d16"

class PlatformThemeResponse(BaseModel):
    bg_color: str = "#090d16"


# --- Schemas de Upload Direto para Nuvem (Presigned URL Backblaze B2) ---
class VideoUploadUrlRequest(BaseModel):
    filename: str
    content_type: Optional[str] = "video/mp4"

class VideoUploadUrlResponse(BaseModel):
    direct_upload: bool
    upload_url: str
    video_url: Optional[str] = None
    final_url: Optional[str] = None
    method: Optional[str] = None

class LessonChapter(BaseModel):
    time: str
    seconds: Optional[float] = 0.0
    title: str
    part_index: Optional[int] = 0

class LessonChaptersUpdateRequest(BaseModel):
    chapters: List[LessonChapter] = []
    video_id: Optional[int] = None

# --- Schemas de Transcrição e Resumo IA da Aula (OpenAI Whisper & GPT) ---
class LessonTranscriptionResponse(BaseModel):
    id: int
    lesson_id: int
    lesson_title: Optional[str] = None
    lesson_description: Optional[str] = None
    full_transcript: Optional[str] = ""
    summary_html: Optional[str] = None
    summary_markdown: Optional[str] = None
    key_takeaways: Optional[List[str]] = None
    chapters: Optional[List[LessonChapter]] = None
    status: str = "ready"
    error_message: Optional[str] = None
    audio_duration_seconds: Optional[float] = None
    prompt_tokens: Optional[int] = None
    completion_tokens: Optional[int] = None
    estimated_cost_usd: Optional[float] = None
    estimated_cost_brl: Optional[float] = None
    estimated_cost_formatted: Optional[str] = None
    agentflow_kb_id: Optional[int] = None
    agentflow_synced_at: Optional[datetime] = None
    progress_percent: Optional[int] = None
    progress_step: Optional[str] = None
    estimated_remaining_seconds: Optional[int] = None
    active_language: Optional[str] = "pt"
    available_translations: Optional[List[str]] = []
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    @field_validator('key_takeaways', mode='before')
    @classmethod
    def parse_key_takeaways(cls, v):
        if isinstance(v, str):
            if not v.strip():
                return []
            try:
                parsed = json.loads(v)
                if isinstance(parsed, list):
                    return parsed
                return [str(parsed)]
            except Exception:
                return [v]
        return v or []

    @field_validator('chapters', mode='before')
    @classmethod
    def parse_chapters(cls, v):
        if isinstance(v, str):
            if not v.strip():
                return []
            try:
                parsed = json.loads(v)
                if isinstance(parsed, list):
                    return parsed
                return []
            except Exception:
                return []
        return v or []

    model_config = ConfigDict(from_attributes=True)


class LessonTranscriptionTriggerRequest(BaseModel):
    language: Optional[str] = "pt"
    video_id: Optional[int] = None
    video_url: Optional[str] = None  # Se informado, usa essa URL específica; caso contrário usa o vídeo padrão da aula
    force_retranscribe: Optional[bool] = False

class LessonMetadataGenerateRequest(BaseModel):
    video_id: Optional[int] = None

class LessonTranscriptionTranslateRequest(BaseModel):
    target_language: str
    target_language_label: Optional[str] = None
    video_id: Optional[int] = None
    force_retranslate: Optional[bool] = False


# --- Schemas de Histórico de Cliques na Página de Vendas ---
class CourseSalesClickUser(BaseModel):
    id: int
    name: str
    email: str
    role: str
    avatar_url: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class CourseSalesClickResponse(BaseModel):
    id: int
    course_id: int
    user_id: int
    created_at: datetime
    user: Optional[CourseSalesClickUser] = None

    model_config = ConfigDict(from_attributes=True)


class CourseSalesClicksListResponse(BaseModel):
    course_id: int
    course_title: str
    total_clicks: int
    total: int = 0
    page: int = 1
    limit: int = 6
    total_pages: int = 1
    clicks: List[CourseSalesClickResponse]


# --- Schema para Atualização em Lote de Capas das Aulas de um Módulo ---
class BatchLessonThumbnailUpdate(BaseModel):
    lesson_ids: List[int] = Field(..., min_length=1, description="Lista de IDs das aulas a serem atualizadas")
    thumbnail_url: str = Field(..., description="URL da nova imagem de capa")


# --- Schema para Atualização em Lote de Ordem das Aulas de um Módulo ---
class LessonOrderItem(BaseModel):
    lesson_id: int = Field(..., description="ID da aula")
    order_index: int = Field(..., ge=0, description="Nova ordem de exibição")


class BatchLessonOrderUpdate(BaseModel):
    items: List[LessonOrderItem] = Field(..., min_length=1, description="Lista de aulas e suas respectivas ordens")






