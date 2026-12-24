"""Drop the fixed user roles.

The values are not converted into roles of the new model and cannot be recovered.

Revision ID: 0009
Revises: 0008
"""

import sqlalchemy as sa
from alembic import op

from necsora_identity import SCHEMA

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def _schema() -> str | None:
    # ALTER TABLE does not follow the schema translation of the other operations.
    return SCHEMA if op.get_bind().dialect.name == "postgresql" else None


def upgrade() -> None:
    with op.batch_alter_table("users", schema=_schema()) as batch:
        batch.drop_column("role")


def downgrade() -> None:
    with op.batch_alter_table("users", schema=_schema()) as batch:
        batch.add_column(sa.Column("role", sa.String(10), nullable=False, server_default="member"))
