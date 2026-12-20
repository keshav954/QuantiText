"""Grant bi_readonly SELECT permission on recommendations table

Revision ID: 0006_grant_bi_readonly_recommendations
Revises: 0005_recommendation_outcomes
Create Date: 2026-12-07
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0006_grant_bi_readonly_recs"
down_revision: str | None = "0005_recommendation_outcomes"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("""
        DO $$
        BEGIN
            GRANT SELECT ON recommendations TO bi_readonly;
        EXCEPTION
            WHEN insufficient_privilege OR undefined_object THEN
                NULL;
        END
        $$;
    """)


def downgrade() -> None:
    op.execute("""
        DO $$
        BEGIN
            REVOKE SELECT ON recommendations FROM bi_readonly;
        EXCEPTION
            WHEN insufficient_privilege OR undefined_object THEN
                NULL;
        END
        $$;
    """)
