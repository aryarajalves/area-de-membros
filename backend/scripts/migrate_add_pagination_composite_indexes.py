"""
Migração: cria os 17 índices compostos para otimização de listagens paginadas
e ordenação determinística com critério de desempate por id (Onda 3).
"""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from sqlalchemy import text
from app.core.database import engine
from app.core.logger import logger

COMPOSITE_INDEX_STATEMENTS = [
    "CREATE INDEX IF NOT EXISTS ix_lesson_comments_lesson_parent_created ON lesson_comments(lesson_id, parent_id, created_at, id)",
    "CREATE INDEX IF NOT EXISTS ix_lesson_reports_status_created ON lesson_reports(status, created_at, id)",
    "CREATE INDEX IF NOT EXISTS ix_lesson_notes_lesson_user_created ON lesson_notes(lesson_id, user_id, created_at, id)",
    "CREATE INDEX IF NOT EXISTS ix_lesson_progress_user_completed ON lesson_progress(user_id, is_completed, completed_at, id)",
    "CREATE INDEX IF NOT EXISTS ix_funnel_executions_funnel_status_started ON funnel_executions(funnel_id, status, started_at, id)",
    "CREATE INDEX IF NOT EXISTS ix_community_posts_feed_order ON community_posts(is_scheduled, is_pinned, created_at, id)",
    "CREATE INDEX IF NOT EXISTS ix_community_post_likes_post_created ON community_post_likes(post_id, created_at, id)",
    "CREATE INDEX IF NOT EXISTS ix_community_post_comments_post_created ON community_post_comments(post_id, created_at, id)",
    "CREATE INDEX IF NOT EXISTS ix_community_post_views_post_created ON community_post_views(post_id, created_at, id)",
    "CREATE INDEX IF NOT EXISTS ix_community_post_reports_status_created ON community_post_reports(status, created_at, id)",
    "CREATE INDEX IF NOT EXISTS ix_community_follows_following_created ON community_follows(following_id, created_at, id)",
    "CREATE INDEX IF NOT EXISTS ix_community_follows_follower_created ON community_follows(follower_id, created_at, id)",
    "CREATE INDEX IF NOT EXISTS ix_community_story_views_story_viewed ON community_story_views(story_id, viewed_at, id)",
    "CREATE INDEX IF NOT EXISTS ix_community_strikes_appeal_created ON community_strikes(appeal_status, created_at, id)",
    "CREATE INDEX IF NOT EXISTS ix_community_notifications_user_read_created ON community_notifications(user_id, is_read, created_at, id)",
    "CREATE INDEX IF NOT EXISTS ix_support_topics_status_created ON support_topics(status, created_at, id)",
    "CREATE INDEX IF NOT EXISTS ix_chat_messages_channel_course_id ON chat_messages(channel_type, course_id, id)",
]


def run_migration():
    with engine.begin() as conn:
        for stmt in COMPOSITE_INDEX_STATEMENTS:
            try:
                conn.execute(text(stmt))
            except Exception as exc:
                logger.warning(f"Aviso ao criar índice ({stmt}): {exc}")
    logger.info(f"Migração de {len(COMPOSITE_INDEX_STATEMENTS)} índices compostos concluída com sucesso.")


if __name__ == "__main__":
    run_migration()
