"""Multi-tenant directory and hourly usage

The 0.1.0 directory (organizations, memberships) is replaced by users and agent clients that
belong to a customer tenant and an application tenant. Version 0.1.0 only ever ran in a test
environment: the old tables are dropped, their rows are not carried over.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-20
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    for table in ("agent_clients", "memberships", "users", "organizations"):
        op.drop_table(table)
    op.create_table(
        "users",
        sa.Column("id", sa.String(26), primary_key=True),
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("display_name", sa.String(200), nullable=False),
        sa.Column("external_subject", sa.String(200), nullable=True),
        sa.Column("role", sa.String(10), nullable=False),
        sa.Column("status", sa.String(12), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deactivated_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("customer_id", "tenant_id", "email", name="uq_user_email"),
        sa.UniqueConstraint("customer_id", "tenant_id", "external_subject", name="uq_user_subject"),
    )
    op.create_index("ix_users_tenant", "users", ["customer_id", "tenant_id", "id"])
    op.create_table(
        "agent_clients",
        sa.Column("id", sa.String(26), primary_key=True),
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False),
        sa.Column("owner_user_id", sa.String(26), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("scopes", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(12), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("customer_id", "tenant_id", "name", name="uq_agent_client_name"),
    )
    op.create_index("ix_agent_clients_tenant", "agent_clients", ["customer_id", "tenant_id", "id"])
    op.create_index("ix_agent_clients_owner_user_id", "agent_clients", ["owner_user_id"])
    op.create_table(
        "usage_hourly",
        sa.Column("customer_id", sa.String(64), primary_key=True),
        sa.Column("tenant_id", sa.String(64), primary_key=True),
        sa.Column("hour", sa.DateTime(timezone=True), primary_key=True),
        sa.Column("operation", sa.String(200), primary_key=True),
        sa.Column("requests", sa.Integer, nullable=False),
        sa.Column("errors", sa.Integer, nullable=False),
        sa.Column("duration_ms", sa.Integer, nullable=False),
    )


def downgrade() -> None:
    raise NotImplementedError("0.1.0 tables are not restored: restore a backup instead")
