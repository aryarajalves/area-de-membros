"""Script de migração idempotente para criar a tabela course_health_audits."""
from sqlalchemy import text

from app.core.database import engine
from app.core.logger import logger


def migrate():
    dialect = engine.dialect.name
    with engine.begin() as conn:
        if dialect == "postgresql":
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS course_health_audits (
                    id SERIAL PRIMARY KEY,
                    trigger_type VARCHAR(20) NOT NULL DEFAULT 'manual',
                    scope VARCHAR(20) NOT NULL DEFAULT 'all',
                    target_course_id INTEGER NULL,
                    target_course_title VARCHAR(255) NULL,
                    triggered_by_user_id INTEGER NULL REFERENCES users(id) ON DELETE SET NULL,
                    status VARCHAR(20) NOT NULL DEFAULT 'ok',
                    total_courses INTEGER NOT NULL DEFAULT 0,
                    total_lessons INTEGER NOT NULL DEFAULT 0,
                    healthy_lessons INTEGER NOT NULL DEFAULT 0,
                    warning_count INTEGER NOT NULL DEFAULT 0,
                    error_count INTEGER NOT NULL DEFAULT 0,
                    duration_ms DOUBLE PRECISION NOT NULL DEFAULT 0.0,
                    avg_db_query_ms DOUBLE PRECISION NOT NULL DEFAULT 0.0,
                    max_db_query_ms DOUBLE PRECISION NOT NULL DEFAULT 0.0,
                    total_sql_queries INTEGER NOT NULL DEFAULT 0,
                    issues_json TEXT NULL,
                    perf_metrics_json TEXT NULL,
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
                )
            """))
        else:
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS course_health_audits (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    trigger_type VARCHAR(20) NOT NULL DEFAULT 'manual',
                    scope VARCHAR(20) NOT NULL DEFAULT 'all',
                    target_course_id INTEGER NULL,
                    target_course_title VARCHAR(255) NULL,
                    triggered_by_user_id INTEGER NULL REFERENCES users(id) ON DELETE SET NULL,
                    status VARCHAR(20) NOT NULL DEFAULT 'ok',
                    total_courses INTEGER NOT NULL DEFAULT 0,
                    total_lessons INTEGER NOT NULL DEFAULT 0,
                    healthy_lessons INTEGER NOT NULL DEFAULT 0,
                    warning_count INTEGER NOT NULL DEFAULT 0,
                    error_count INTEGER NOT NULL DEFAULT 0,
                    duration_ms REAL NOT NULL DEFAULT 0.0,
                    avg_db_query_ms REAL NOT NULL DEFAULT 0.0,
                    max_db_query_ms REAL NOT NULL DEFAULT 0.0,
                    total_sql_queries INTEGER NOT NULL DEFAULT 0,
                    issues_json TEXT NULL,
                    perf_metrics_json TEXT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL
                )
            """))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_course_health_audits_trigger_type ON course_health_audits(trigger_type)"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_course_health_audits_status ON course_health_audits(status)"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_course_health_audits_created_id ON course_health_audits(created_at, id)"))
    logger.info("[MIGRATE] Tabela course_health_audits verificada/criada com sucesso.")


if __name__ == "__main__":
    migrate()
