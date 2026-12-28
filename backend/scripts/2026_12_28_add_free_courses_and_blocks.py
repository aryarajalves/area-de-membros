"""
Migração: Adiciona suporte a Cursos Gratuitos (courses.is_free) e Bloqueio Individual por Aluno (user_course_blocks).
Suporta PostgreSQL e SQLite de forma idempotente.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import text
from app.core.database import engine
from app.core.logger import logger


def migrate():
    is_postgres = "postgresql" in engine.dialect.name
    with engine.connect() as conn:
        with conn.begin():
            if is_postgres:
                conn.execute(text("""
                    ALTER TABLE courses ADD COLUMN IF NOT EXISTS is_free BOOLEAN NOT NULL DEFAULT FALSE;
                    CREATE INDEX IF NOT EXISTS ix_courses_is_free ON courses(is_free);
                    CREATE TABLE IF NOT EXISTS user_course_blocks (
                        id SERIAL PRIMARY KEY,
                        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                        course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
                        created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                        CONSTRAINT uq_user_course_block UNIQUE (user_id, course_id)
                    );
                    CREATE INDEX IF NOT EXISTS ix_user_course_blocks_user_id ON user_course_blocks(user_id);
                    CREATE INDEX IF NOT EXISTS ix_user_course_blocks_course_id ON user_course_blocks(course_id);
                """))
            else:
                for sql in (
                    "ALTER TABLE courses ADD COLUMN is_free BOOLEAN NOT NULL DEFAULT 0",
                    "CREATE INDEX IF NOT EXISTS ix_courses_is_free ON courses(is_free)",
                    "CREATE TABLE IF NOT EXISTS user_course_blocks (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, CONSTRAINT uq_user_course_block UNIQUE (user_id, course_id))",
                    "CREATE INDEX IF NOT EXISTS ix_user_course_blocks_user_id ON user_course_blocks(user_id)",
                    "CREATE INDEX IF NOT EXISTS ix_user_course_blocks_course_id ON user_course_blocks(course_id)",
                ):
                    try:
                        conn.execute(text(sql))
                    except Exception:
                        pass
    logger.info("[MIGRATION] Coluna courses.is_free e tabela user_course_blocks aplicadas com sucesso.")


if __name__ == "__main__":
    migrate()
