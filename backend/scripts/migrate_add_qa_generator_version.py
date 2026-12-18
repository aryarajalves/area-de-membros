"""
Script de migração idempotente para adicionar a coluna `qa_generator_version`
na tabela `ai_knowledge_chunks`.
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
            cols = [row[1] for row in conn.execute(text("PRAGMA table_info(ai_knowledge_chunks)")).fetchall()]
            if "qa_generator_version" not in cols:
                conn.execute(text("ALTER TABLE ai_knowledge_chunks ADD COLUMN qa_generator_version INTEGER NULL DEFAULT 1"))
                logger.info("[MIGRATION] Coluna qa_generator_version adicionada em ai_knowledge_chunks (SQLite).")
        else:
            conn.execute(text("ALTER TABLE ai_knowledge_chunks ADD COLUMN IF NOT EXISTS qa_generator_version INTEGER NULL DEFAULT 1;"))
            logger.info("[MIGRATION] Coluna qa_generator_version verificada/adicionada em ai_knowledge_chunks (PostgreSQL).")


if __name__ == "__main__":
    run_migration()
