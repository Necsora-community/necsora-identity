"""Profiles: sets of roles.

Revision ID: 0010
Revises: 0009
"""

import sqlalchemy as sa
from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def _tenant() -> list[sa.Column]:
    return [
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False),
    ]


def upgrade() -> None:
    op.create_table(
        "profiles",
        sa.Column("id", sa.String(26), primary_key=True),
        *_tenant(),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("name_key", sa.String(300), nullable=False),
        sa.Column("valid_from", sa.Date(), nullable=False),
        sa.Column("valid_to", sa.Date(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("customer_id", "tenant_id", "name_key", name="uq_profile_name"),
    )
    op.create_index("ix_profiles_tenant", "profiles", ["customer_id", "tenant_id", "id"])
    op.create_table(
        "profile_roles",
        sa.Column("profile_id", sa.String(26), sa.ForeignKey("profiles.id"), primary_key=True),
        sa.Column("role_id", sa.String(26), sa.ForeignKey("roles.id"), primary_key=True),
        *_tenant(),
    )
    op.create_index("ix_profile_roles_role", "profile_roles", ["role_id"])
    op.create_table(
        "profile_assignments",
        sa.Column("profile_id", sa.String(26), sa.ForeignKey("profiles.id"), primary_key=True),
        sa.Column("subject_id", sa.String(26), primary_key=True),
        sa.Column("subject_type", sa.String(5), nullable=False),
        *_tenant(),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_profile_assignments_subject",
        "profile_assignments",
        ["customer_id", "tenant_id", "subject_id"],
    )


def downgrade() -> None:
    for table in ("profile_assignments", "profile_roles", "profiles"):
        op.drop_table(table)
