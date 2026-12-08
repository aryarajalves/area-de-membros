"""Migração idempotente para criar a tabela community_comment_reactions."""

from sqlalchemy import text
from app.core.database import Base, engine
from app.models.community_feed import CommunityCommentReaction  # noqa: F401


def run_migration():
    Base.metadata.create_all(bind=engine, tables=[CommunityCommentReaction.__table__])
    with engine.begin() as conn:
        conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_community_comment_reactions_comment "
                "ON community_comment_reactions (comment_id)"
            )
        )
    print("Migração community_comment_reactions concluída com sucesso.")


if __name__ == "__main__":
    run_migration()
