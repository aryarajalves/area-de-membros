"""
Migração: adiciona a coluna summary_data_json na tabela lesson_videos
para armazenar o resumo, capítulos (minutagem 00:00..fim da parte), pontos-chave
e custos de IA isolados por cada parte de vídeo da aula.
"""
import os
import sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from sqlalchemy import text
from app.core.database import engine
from app.core.logger import logger


def run_migration():
    with engine.begin() as conn:
        dialect = engine.dialect.name
        if dialect == "postgresql":
            conn.execute(text("ALTER TABLE lesson_videos ADD COLUMN IF NOT EXISTS summary_data_json TEXT;"))
        else:
            try:
                conn.execute(text("ALTER TABLE lesson_videos ADD COLUMN summary_data_json TEXT NULL;"))
            except Exception:
                pass
    logger.info("Migração summary_data_json em lesson_videos concluída com sucesso.")


if __name__ == "__main__":
    run_migration()
