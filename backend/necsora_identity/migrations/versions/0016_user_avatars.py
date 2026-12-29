"""Profile photos

Revision ID: 0016
Revises: 0015
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.schema import CreateSequence, DropSequence

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None

SEQUENCE = sa.Sequence("seq_user_avatars")


def upgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        op.execute(CreateSequence(SEQUENCE))
    op.create_table(
        "user_avatars",
        sa.Column(
            "id_user_avatars",
            sa.BigInteger().with_variant(sa.Integer, "sqlite"),
            primary_key=True,
            autoincrement=False,
        ),
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("subject", sa.String(200), nullable=False),
        sa.Column("content_type", sa.String(20), nullable=False),
        sa.Column("data", sa.LargeBinary, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.String(200), nullable=False),
        sa.Column("updated_by", sa.String(200), nullable=False),
        sa.UniqueConstraint("customer_id", "subject", name="uq_user_avatars"),
    )


def downgrade() -> None:
    op.drop_table("user_avatars")
    if op.get_bind().dialect.name == "postgresql":
        op.execute(DropSequence(SEQUENCE))
