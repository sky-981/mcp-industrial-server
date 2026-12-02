"""create maintenance plans"""

import sqlalchemy as sa

from alembic import op

revision = "364fe7f460c2"
down_revision = "08077731a514"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "maintenance_plans",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "machine_id", sa.Uuid(), sa.ForeignKey("machines.id"), nullable=False
        ),
        sa.Column("event_type", sa.String(50), nullable=False),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_maintenance_plans_machine_schedule",
        "maintenance_plans",
        ["machine_id", "scheduled_at"],
    )


def downgrade() -> None:
    op.drop_table("maintenance_plans")
