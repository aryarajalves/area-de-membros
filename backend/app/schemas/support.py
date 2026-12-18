from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class SupportLessonItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str


class SupportModuleItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    lessons: List[SupportLessonItem] = []


class SupportCourseItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    item_type: Optional[str] = "course"
    thumbnail_url: Optional[str] = None
    is_support_locked: bool = False
    support_locked_until: Optional[datetime] = None
    support_locked_reason: Optional[str] = None
    modules: List[SupportModuleItem] = []


class SupportAuthor(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    role: str


class LastReplyInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    author_name: str
    role: str
    created_at: datetime


class SupportReplyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    topic_id: int
    content: str
    image_url: Optional[str] = None
    is_instructor_reply: bool
    is_solution: bool = False
    created_at: datetime
    author: SupportAuthor


class SupportTopicListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    content: str
    image_url: Optional[str] = None
    image_urls: List[str] = []
    module_id: Optional[int] = None
    lesson_id: Optional[int] = None
    module_title: Optional[str] = None
    lesson_title: Optional[str] = None
    status: str
    likes_count: int
    replies_count: int
    liked_by_me: bool
    has_solution: bool = False
    is_pinned: bool = False
    is_favorited: bool = False
    course: SupportCourseItem
    author: SupportAuthor
    last_reply: Optional[LastReplyInfo] = None
    created_at: datetime


class SupportTopicDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    content: str
    image_url: Optional[str] = None
    image_urls: List[str] = []
    module_id: Optional[int] = None
    lesson_id: Optional[int] = None
    module_title: Optional[str] = None
    lesson_title: Optional[str] = None
    status: str
    likes_count: int
    liked_by_me: bool
    has_solution: bool = False
    is_pinned: bool = False
    is_favorited: bool = False
    course: SupportCourseItem
    author: SupportAuthor
    created_at: datetime
    last_reply_user_name: Optional[str] = None
    last_reply_at: Optional[datetime] = None
    replies: List[SupportReplyResponse] = []


class SupportTopicListResponse(BaseModel):
    items: List[SupportTopicListItem]
    total: int
    page: int
    page_size: int


class SupportTopicCreate(BaseModel):
    course_id: int
    title: str = Field(..., min_length=3, max_length=200)
    content: str = Field(..., min_length=5, max_length=20000)
    image_url: Optional[str] = Field(None, max_length=2048)
    image_urls: Optional[List[str]] = Field(None, max_length=10)
    module_id: Optional[int] = None
    lesson_id: Optional[int] = None


class SupportReplyCreate(BaseModel):
    content: str = Field(..., min_length=1, max_length=20000)
    image_url: Optional[str] = Field(None, max_length=2048)


class SupportStatusUpdate(BaseModel):
    status: str = Field(..., pattern="^(open|resolving|resolved|closed)$")


class SupportTopicUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=3, max_length=200)
    content: Optional[str] = Field(None, min_length=5, max_length=20000)


class SupportReplyUpdate(BaseModel):
    content: str = Field(..., min_length=1, max_length=20000)


class SupportStatsResponse(BaseModel):
    total_topics: int
    unanswered_count: int
    resolved_count: int
    resolution_rate_pct: int
    active_members_count: int


class SupportTopicPinResponse(BaseModel):
    pinned: bool
    message: str
    total_pinned: int

