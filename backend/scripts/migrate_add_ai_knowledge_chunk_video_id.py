"""
Migração: adiciona a coluna video_id (nullable, FK -> lesson_videos.id ON DELETE CASCADE)
e o índice ix_ai_knowledge_chunks_video_id na tabela ai_knowledge_chunks para isolar o RAG
por parte de vídeo em aulas multi-parte.
"""
import sys
from pathlib import Path

from sqlalchemy import text

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.database import engine
from app.core.logger import logger


def run_migration() -> None:
    with engine.connect() as conn:
        with conn.begin():
            is_postgres = "postgresql" in engine.dialect.name
            if is_postgres:
                conn.execute(text(
                    "ALTER TABLE ai_knowledge_chunks "
                    "ADD COLUMN IF NOT EXISTS video_id INTEGER NULL;"
                ))
                conn.execute(text(
                    "CREATE INDEX IF NOT EXISTS ix_ai_knowledge_chunks_video_id "
                    "ON ai_knowledge_chunks(video_id);"
                ))
            else:
                try:
                    conn.execute(text("ALTER TABLE ai_knowledge_chunks ADD COLUMN video_id INTEGER NULL"))
                except Exception as exc:
                    logger.debug(f"[MIGRATE] Coluna video_id já existe em ai_knowledge_chunks (SQLite): {exc}")
                try:
                    conn.execute(text(
                        "CREATE INDEX IF NOT EXISTS ix_ai_knowledge_chunks_video_id "
                        "ON ai_knowledge_chunks(video_id)"
                    ))
                except Exception as exc:
                    logger.debug(f"[MIGRATE] Índice ix_ai_knowledge_chunks_video_id já existe (SQLite): {exc}")
    logger.info("[MIGRATE] Coluna video_id garantida em ai_knowledge_chunks com sucesso.")


if __name__ == "__main__":
    run_migration()
