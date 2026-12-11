"""Script rastreável de migração para adicionar colunas de leitura administrativa em lesson_comments."""
from sqlalchemy import text
from app.core.database import engine
from app.core.logger import logger


def migrate():
    with engine.connect() as conn:
        with conn.begin():
            is_postgres = "postgresql" in engine.dialect.name
            if is_postgres:
                conn.execute(text("""
                    ALTER TABLE lesson_comments ADD COLUMN IF NOT EXISTS is_read_by_admin BOOLEAN NOT NULL DEFAULT FALSE;
                    ALTER TABLE lesson_comments ADD COLUMN IF NOT EXISTS read_at TIMESTAMP WITHOUT TIME ZONE NULL;
                    ALTER TABLE lesson_comments ADD COLUMN IF NOT EXISTS read_by_user_id INTEGER NULL REFERENCES users(id) ON DELETE SET NULL;
                    CREATE INDEX IF NOT EXISTS ix_lesson_comments_is_read_by_admin ON lesson_comments(is_read_by_admin);
                    CREATE INDEX IF NOT EXISTS ix_lesson_comments_read_by_user_id ON lesson_comments(read_by_user_id);
                """))
            else:
                for sql in (
                    "ALTER TABLE lesson_comments ADD COLUMN is_read_by_admin BOOLEAN NOT NULL DEFAULT 0",
                    "ALTER TABLE lesson_comments ADD COLUMN read_at TIMESTAMP NULL",
                    "ALTER TABLE lesson_comments ADD COLUMN read_by_user_id INTEGER NULL",
                    "CREATE INDEX IF NOT EXISTS ix_lesson_comments_is_read_by_admin ON lesson_comments(is_read_by_admin)",
                    "CREATE INDEX IF NOT EXISTS ix_lesson_comments_read_by_user_id ON lesson_comments(read_by_user_id)",
                ):
                    try:
                        conn.execute(text(sql))
                    except Exception:
                        pass
            logger.info("[MIGRATE] Colunas is_read_by_admin, read_at e read_by_user_id verificadas em lesson_comments.")


if __name__ == "__main__":
    migrate()
