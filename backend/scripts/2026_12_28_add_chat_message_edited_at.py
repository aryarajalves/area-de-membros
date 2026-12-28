"""
Migração: Adiciona coluna edited_at na tabela chat_messages para suporte à edição de mensagens no chat.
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
                conn.execute(text(
                    "ALTER TABLE chat_messages ADD COLUMN IF NOT EXISTS edited_at TIMESTAMP WITH TIME ZONE NULL;"
                ))
            else:
                try:
                    conn.execute(text("ALTER TABLE chat_messages ADD COLUMN edited_at TIMESTAMP NULL"))
                except Exception:
                    pass
    logger.info("[MIGRATION] Coluna chat_messages.edited_at aplicada com sucesso.")


if __name__ == "__main__":
    migrate()
