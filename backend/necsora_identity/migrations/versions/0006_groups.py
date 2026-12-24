"""Groups of users and agents

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-23
"""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "groups",
        sa.Column("id", sa.String(26), primary_key=True),
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("name_key", sa.String(300), nullable=False),
        sa.Column("valid_from", sa.Date, nullable=False),
        sa.Column("valid_to", sa.Date),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("customer_id", "tenant_id", "name_key", name="uq_group_name"),
    )
    op.create_index("ix_groups_tenant", "groups", ["customer_id", "tenant_id", "id"])
    op.create_table(
        "group_members",
        sa.Column("group_id", sa.String(26), sa.ForeignKey("groups.id"), primary_key=True),
        sa.Column("member_id", sa.String(26), primary_key=True),
        sa.Column("member_type", sa.String(5), nullable=False),
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False),
        sa.Column("added_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_group_members_member",
        "group_members",
        ["customer_id", "tenant_id", "member_id", "group_id"],
    )


def downgrade() -> None:
    op.drop_table("group_members")
    op.drop_table("groups")
