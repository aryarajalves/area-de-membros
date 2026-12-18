"""Script de migração idempotente para adicionar a coluna `comment` em `lesson_ratings`."""

from sqlalchemy import text

from app.core.database import engine
from app.core.logger import logger


def migrate() -> None:
    """Adiciona a coluna opcional `comment` na tabela `lesson_ratings`."""
    dialect = engine.dialect.name
    with engine.begin() as conn:
        if dialect == "postgresql":
            conn.execute(text("ALTER TABLE lesson_ratings ADD COLUMN IF NOT EXISTS comment TEXT NULL;"))
        else:
            cols = [row[1] for row in conn.execute(text("PRAGMA table_info(lesson_ratings)")).fetchall()]
            if "comment" not in cols:
                conn.execute(text("ALTER TABLE lesson_ratings ADD COLUMN comment TEXT NULL"))
    logger.info("Migração lesson_ratings.comment concluída com sucesso (%s).", dialect)


if __name__ == "__main__":
    migrate()
