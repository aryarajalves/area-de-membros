"""
Migração: Adiciona suporte a Convites Coletivos (invites.max_uses, uses_count, allow_existing_users)
e tabela de rastreamento de resgates (invite_redemptions).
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
                    ALTER TABLE invites ADD COLUMN IF NOT EXISTS max_uses INTEGER DEFAULT 1;
                    ALTER TABLE invites ADD COLUMN IF NOT EXISTS uses_count INTEGER NOT NULL DEFAULT 0;
                    ALTER TABLE invites ADD COLUMN IF NOT EXISTS allow_existing_users BOOLEAN NOT NULL DEFAULT FALSE;
                    CREATE TABLE IF NOT EXISTS invite_redemptions (
                        id SERIAL PRIMARY KEY,
                        invite_id INTEGER NOT NULL,
                        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                        created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                        CONSTRAINT uq_invite_redemption_user UNIQUE (invite_id, user_id)
                    );
                    CREATE INDEX IF NOT EXISTS ix_invite_redemptions_invite_id ON invite_redemptions(invite_id);
                    CREATE INDEX IF NOT EXISTS ix_invite_redemptions_user_id ON invite_redemptions(user_id);
                """))
            else:
                for sql in (
                    "ALTER TABLE invites ADD COLUMN max_uses INTEGER DEFAULT 1",
                    "ALTER TABLE invites ADD COLUMN uses_count INTEGER NOT NULL DEFAULT 0",
                    "ALTER TABLE invites ADD COLUMN allow_existing_users BOOLEAN NOT NULL DEFAULT 0",
                    "CREATE TABLE IF NOT EXISTS invite_redemptions (id INTEGER PRIMARY KEY AUTOINCREMENT, invite_id INTEGER NOT NULL, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, CONSTRAINT uq_invite_redemption_user UNIQUE (invite_id, user_id))",
                    "CREATE INDEX IF NOT EXISTS ix_invite_redemptions_invite_id ON invite_redemptions(invite_id)",
                    "CREATE INDEX IF NOT EXISTS ix_invite_redemptions_user_id ON invite_redemptions(user_id)",
                ):
                    try:
                        conn.execute(text(sql))
                    except Exception:
                        pass
    logger.info("[MIGRATION] Campos de convite coletivo e tabela invite_redemptions aplicados com sucesso.")


if __name__ == "__main__":
    migrate()
