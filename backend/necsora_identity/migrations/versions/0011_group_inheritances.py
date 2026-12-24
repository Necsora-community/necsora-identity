"""Inheritance relations between groups.

Revision ID: 0011
Revises: 0010
"""

import sqlalchemy as sa
from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "group_inheritances",
        sa.Column("customer_id", sa.String(64), primary_key=True),
        sa.Column("tenant_id", sa.String(64), primary_key=True),
        sa.Column("group_id", sa.String(26), sa.ForeignKey("groups.id"), primary_key=True),
        sa.Column(
            "inherited_group_id", sa.String(26), sa.ForeignKey("groups.id"), primary_key=True
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_group_inheritances_inherited",
        "group_inheritances",
        ["customer_id", "tenant_id", "inherited_group_id"],
    )


def downgrade() -> None:
    op.drop_table("group_inheritances")
