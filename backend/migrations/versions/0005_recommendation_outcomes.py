"""Add recommendation_outcomes table for empirical closed-loop tracking

Revision ID: 0005_recommendation_outcomes
Revises: 0004_grant_bi_readonly_tables
Create Date: 2026-10-25
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005_recommendation_outcomes"
down_revision: str | None = "0004_grant_bi_readonly_tables"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "recommendation_outcomes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "org_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("orgs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "recommendation_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("recommendations.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "product_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("products.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("action_type", sa.String(50), nullable=False),
        sa.Column("status", sa.String(30), nullable=False, server_default="pending"),
        sa.Column("approval_date", sa.Date(), nullable=False),
        sa.Column("evaluation_due_date", sa.Date(), nullable=False),
        sa.Column("lead_time_days", sa.Integer(), nullable=False, server_default="7"),
        sa.Column("baseline_demand", sa.Float(), nullable=True),
        sa.Column("expected_impact_gbp", sa.Float(), nullable=True),
        sa.Column("actual_sales_qty", sa.Integer(), nullable=True),
        sa.Column("actual_revenue", sa.Float(), nullable=True),
        sa.Column("sales_variance", sa.Float(), nullable=True),
        sa.Column("variance_pct", sa.Float(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("evaluated_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_recommendation_outcomes_org_status", "recommendation_outcomes", ["org_id", "status"]
    )
    op.create_index(
        "ix_recommendation_outcomes_rec_id", "recommendation_outcomes", ["recommendation_id"]
    )

    # Grant read access to the BI readonly role
    op.execute("""
        DO $$
        BEGIN
            GRANT SELECT ON recommendation_outcomes TO bi_readonly;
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
            REVOKE SELECT ON recommendation_outcomes FROM bi_readonly;
        EXCEPTION
            WHEN insufficient_privilege OR undefined_object THEN
                NULL;
        END
        $$;
    """)
    op.drop_table("recommendation_outcomes")
