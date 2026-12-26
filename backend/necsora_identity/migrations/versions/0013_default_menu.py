"""Default menu items.

Revision ID: 0013
Revises: 0012
"""

import sqlalchemy as sa
from alembic import op

from necsora_identity import SCHEMA

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def _schema() -> str | None:
    # ALTER TABLE does not follow the schema translation of the other operations.
    return SCHEMA if op.get_bind().dialect.name == "postgresql" else None


def upgrade() -> None:
    column = sa.Column("default_key", sa.String(64), nullable=True)
    op.add_column("menu_items", column, schema=_schema())
    op.create_index(
        "uq_menu_items_default",
        "menu_items",
        ["customer_id", "tenant_id", "default_key"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("uq_menu_items_default", "menu_items")
    with op.batch_alter_table("menu_items", schema=_schema()) as batch:
        batch.drop_column("default_key")
