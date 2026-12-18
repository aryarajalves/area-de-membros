"""Script de migração idempotente para adicionar `video_id` em anexos, anotações, comentários e Tutor IA."""

from sqlalchemy import text

from app.core.database import engine
from app.core.logger import logger

TABLES = ("lesson_attachments", "lesson_notes", "lesson_comments", "ai_tutor_messages")


def migrate() -> None:
    """Adiciona coluna opcional `video_id` e índice para isolamento 100% por parte da aula."""
    dialect = engine.dialect.name
    with engine.begin() as conn:
        for tbl in TABLES:
            if dialect == "postgresql":
                conn.execute(
                    text(
                        f"ALTER TABLE {tbl} ADD COLUMN IF NOT EXISTS "
                        "video_id INTEGER NULL REFERENCES lesson_videos(id) ON DELETE SET NULL;"
                    )
                )
                conn.execute(text(f"CREATE INDEX IF NOT EXISTS ix_{tbl}_video_id ON {tbl}(video_id);"))
            else:
                cols = [row[1] for row in conn.execute(text(f"PRAGMA table_info({tbl})")).fetchall()]
                if "video_id" not in cols:
                    conn.execute(text(f"ALTER TABLE {tbl} ADD COLUMN video_id INTEGER NULL"))
                conn.execute(text(f"CREATE INDEX IF NOT EXISTS ix_{tbl}_video_id ON {tbl}(video_id)"))
    logger.info("Migração video_id concluída com sucesso (%s).", dialect)


if __name__ == "__main__":
    migrate()
