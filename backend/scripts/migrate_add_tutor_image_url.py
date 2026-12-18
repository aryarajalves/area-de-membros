"""
Script de migração idempotente para adicionar a coluna `image_url` na tabela `ai_tutor_messages`.
"""
import os
import sys
from sqlalchemy import text

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import engine  # noqa: E402
from app.core.logger import logger  # noqa: E402


def run_migration():
    dialect = engine.dialect.name
    with engine.begin() as conn:
        if dialect == "sqlite":
            cols = [row[1] for row in conn.execute(text("PRAGMA table_info(ai_tutor_messages)")).fetchall()]
            if "image_url" not in cols:
                conn.execute(text("ALTER TABLE ai_tutor_messages ADD COLUMN image_url VARCHAR(1000) NULL"))
                logger.info("[MIGRATION] Coluna image_url adicionada em ai_tutor_messages (SQLite).")
            else:
                logger.info("[MIGRATION] Coluna image_url já existe em ai_tutor_messages (SQLite).")
        else:
            conn.execute(text("ALTER TABLE ai_tutor_messages ADD COLUMN IF NOT EXISTS image_url VARCHAR(1000) NULL;"))
            logger.info("[MIGRATION] Coluna image_url verificada/adicionada em ai_tutor_messages (PostgreSQL).")


if __name__ == "__main__":
    run_migration()
