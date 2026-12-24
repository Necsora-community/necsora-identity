"""Predefined groups of modules.

Revision ID: 0007
Revises: 0006
"""

import sqlalchemy as sa
from alembic import op

from necsora_identity import SCHEMA

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None

COLUMNS = ["customer_id", "tenant_id", "name_key"]


def _schema() -> str | None:
    # ALTER TABLE does not follow the schema translation of the other operations.
    return SCHEMA if op.get_bind().dialect.name == "postgresql" else None


def upgrade() -> None:
    # batch mode: SQLite cannot change a constraint in place
    with op.batch_alter_table("groups", schema=_schema()) as batch:
        batch.add_column(sa.Column("module", sa.String(64), nullable=False, server_default=""))
        batch.drop_constraint("uq_group_name", type_="unique")
        batch.create_unique_constraint(
            "uq_group_name", ["customer_id", "tenant_id", "module", "name_key"]
        )


def downgrade() -> None:
    # Fails, rather than losing data, if two modules have a group with the same name.
    with op.batch_alter_table("groups", schema=_schema()) as batch:
        batch.drop_constraint("uq_group_name", type_="unique")
        batch.create_unique_constraint("uq_group_name", COLUMNS)
        batch.drop_column("module")
