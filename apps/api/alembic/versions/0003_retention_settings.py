"""Store retention periods set in Studio; without a row the API uses 30 days."""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "retention_settings",
        sa.Column("id", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("snapshots_days", sa.Integer(), nullable=False),
        sa.Column("alerts_days", sa.Integer(), nullable=False),
        sa.Column("deliveries_days", sa.Integer(), nullable=False),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name="pk_retention_settings"),
        sa.CheckConstraint("id = 1", name="retention_settings_singleton"),
        sa.CheckConstraint(
            "snapshots_days >= 0 AND alerts_days >= 0 AND deliveries_days >= 0",
            name="retention_settings_days",
        ),
    )


def downgrade() -> None:
    op.drop_table("retention_settings")
