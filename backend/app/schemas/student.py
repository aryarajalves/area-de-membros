from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime, date

class StudentCourseProgressItem(BaseModel):
    course_id: int
    course_title: str
    item_type: Optional[str] = "course"
    thumbnail_url: Optional[str] = None
    access_duration: Optional[str] = "lifetime"
    enrolled_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    is_expired: bool = False
    days_remaining: Optional[int] = None
    time_progress_percent: Optional[int] = None
    total_lessons: int = 0
    completed_lessons: int = 0
    progress_percent: int = 0
    last_lesson_title: Optional[str] = None
    last_activity_at: Optional[datetime] = None

from app.schemas.gamification import GamificationHistoryItem
from app.schemas.student_tag import StudentTagAssignmentItem

class StudentListItem(BaseModel):
    id: int
    name: str
    email: str
    is_active: bool
    phone: Optional[str] = None
    created_at: Optional[datetime] = None
    courses: List[StudentCourseProgressItem] = []
    tags: List[StudentTagAssignmentItem] = []
    total_courses: int = 0
    overall_progress_percent: int = 0
    total_points: int = 0
    gamification_badge: Optional[str] = None
    level: int = 1
    level_title: str = "Bronze I"
    level_badge: str = "🛡️ Bronze I"
    level_tier: str = "Bronze"
    level_color: str = "#cd7f32"
    points_to_next_level: int = 25
    level_progress_percent: int = 0
    is_max_level: bool = False
    confirmed_events_count: int = 0
    is_online: bool = False
    last_seen_at: Optional[datetime] = None
    avatar_url: Optional[str] = None
    birth_date: Optional[date] = None

class StudentGamificationHistoryResponse(BaseModel):
    student_id: int
    student_name: str
    total_points: int
    current_rank: int
    badge: str
    level: int = 1
    level_title: str = "Bronze I"
    level_badge: str = "🛡️ Bronze I"
    level_tier: str = "Bronze"
    level_color: str = "#cd7f32"
    current_level_min_points: int = 0
    next_level_min_points: Optional[int] = 25
    points_to_next_level: int = 25
    level_progress_percent: int = 0
    is_max_level: bool = False
    history: List[GamificationHistoryItem]

class StudentListResponse(BaseModel):
    items: List[StudentListItem]
    total: int
    page: int
    limit: int
    pages: int

class StudentImportResponse(BaseModel):
    total_processed: int
    created_count: int
    updated_count: int
    errors_count: int
    errors: List[str] = []

class StudentLessonActivityItem(BaseModel):
    lesson_id: int
    lesson_title: str
    module_id: Optional[int] = None
    module_order: Optional[int] = None
    module_title: Optional[str] = None
    is_completed: bool = True
    completed_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class PaginatedStudentLessonHistoryResponse(BaseModel):
    items: List[StudentLessonActivityItem] = []
    total: int = 0
    page: int = 1
    limit: int = 20
    total_pages: int = 1

class StudentTriggerWebhookRequest(BaseModel):
    event: str
    lesson_id: Optional[int] = None
    webhook_id: Optional[int] = None

class StudentTriggerWebhookResponse(BaseModel):
    status: str
    dispatched_count: int
    message: str
    event: str

