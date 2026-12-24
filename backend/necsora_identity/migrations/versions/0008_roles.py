"""Declared permissions, roles and assignments.

Revision ID: 0008
Revises: 0007
"""

import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def _tenant() -> list[sa.Column]:
    return [
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False),
    ]


def upgrade() -> None:
    op.create_table(
        "permissions",
        sa.Column("customer_id", sa.String(64), primary_key=True),
        sa.Column("tenant_id", sa.String(64), primary_key=True),
        sa.Column("module", sa.String(64), primary_key=True),
        sa.Column("kind", sa.String(8), primary_key=True),
        sa.Column("name", sa.String(100), primary_key=True),
        sa.Column("scope", sa.String(100), nullable=False),
    )
    op.create_table(
        "roles",
        sa.Column("id", sa.String(26), primary_key=True),
        *_tenant(),
        sa.Column("module", sa.String(64), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("name_key", sa.String(300), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("customer_id", "tenant_id", "module", "name_key", name="uq_role_name"),
    )
    op.create_index("ix_roles_tenant", "roles", ["customer_id", "tenant_id", "id"])
    op.create_table(
        "role_permissions",
        sa.Column("role_id", sa.String(26), sa.ForeignKey("roles.id"), primary_key=True),
        sa.Column("module", sa.String(64), primary_key=True),
        sa.Column("kind", sa.String(8), primary_key=True),
        sa.Column("name", sa.String(100), primary_key=True),
        *_tenant(),
    )
    op.create_table(
        "role_assignments",
        sa.Column("role_id", sa.String(26), sa.ForeignKey("roles.id"), primary_key=True),
        sa.Column("subject_id", sa.String(26), primary_key=True),
        sa.Column("subject_type", sa.String(5), nullable=False),
        *_tenant(),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_role_assignments_subject",
        "role_assignments",
        ["customer_id", "tenant_id", "subject_id"],
    )


def downgrade() -> None:
    for table in ("role_assignments", "role_permissions", "roles", "permissions"):
        op.drop_table(table)
