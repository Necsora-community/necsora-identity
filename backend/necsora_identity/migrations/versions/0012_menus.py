"""Menu items and the roles that see them.

Revision ID: 0012
Revises: 0011
"""

import sqlalchemy as sa
from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "menu_items",
        sa.Column("id", sa.String(26), primary_key=True),
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False),
        sa.Column("parent_id", sa.String(26), sa.ForeignKey("menu_items.id")),
        sa.Column("description", sa.String(200), nullable=False),
        sa.Column("notes", sa.String(2000)),
        sa.Column("url", sa.String(2000)),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_menu_items_parent", "menu_items", ["customer_id", "tenant_id", "parent_id"])
    op.create_table(
        "menu_item_roles",
        sa.Column("menu_item_id", sa.String(26), sa.ForeignKey("menu_items.id"), primary_key=True),
        sa.Column("role_id", sa.String(26), sa.ForeignKey("roles.id"), primary_key=True),
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False),
    )
    op.create_index("ix_menu_item_roles_role", "menu_item_roles", ["role_id"])


def downgrade() -> None:
    op.drop_table("menu_item_roles")
    op.drop_table("menu_items")
