"""Domain tables for the fields with a finite set of values

Each field now references a row of ``enum_<domain>``, which holds the code, its descriptions
and the dates it is valid. The existing values are kept.

Revision ID: 0015
Revises: 0014
"""

from datetime import date

import sqlalchemy as sa
from alembic import op
from sqlalchemy.schema import CreateSequence, DropSequence

from necsora_identity import SCHEMA

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None

VALID_FROM = date(2026, 1, 1)
KEY = sa.BigInteger().with_variant(sa.Integer, "sqlite")

# domain -> (code, English description, Italian description)
DOMAINS = {
    "user_status": [
        ("active", "Active", "Attivo"),
        ("deactivated", "Deactivated", "Disattivato"),
    ],
    "agent_client_status": [
        ("active", "Active", "Attivo"),
        ("revoked", "Revoked", "Revocato"),
    ],
    "member_type": [
        ("user", "User", "Utente"),
        ("agent", "Agent", "Agente"),
    ],
    "subject_type": [
        ("user", "User", "Utente"),
        ("agent", "Agent", "Agente"),
        ("group", "Group", "Gruppo"),
    ],
    "permission_kind": [
        ("function", "Function", "Funzione"),
        ("data", "Data type", "Tipo di dato"),
    ],
}

# table, former column, domain, its length, nullable, former server default
FIELDS = [
    ("users", "status", "user_status", 12, False, None),
    ("agent_clients", "status", "agent_client_status", 12, False, None),
    ("group_members", "member_type", "member_type", 5, False, None),
    ("permissions", "kind", "permission_kind", 8, False, None),
    ("role_permissions", "kind", "permission_kind", 8, False, None),
    ("role_assignments", "subject_type", "subject_type", 5, False, None),
    ("profile_assignments", "subject_type", "subject_type", 5, False, None),
]

# unique constraints and indexes naming a former column: table, unique, name, columns
NAMED = [
    ("permissions", True, "uq_permissions", ["customer_id", "tenant_id", "module", "kind", "name"]),
    ("role_permissions", True, "uq_role_permissions", ["id_roles", "module", "kind", "name"]),
]


def _table(name: str, *columns: str) -> sa.Table:
    # Table, not table(): only these are moved to the component schema
    return sa.Table(name, sa.MetaData(), *[sa.Column(column) for column in columns])


def _create_domain(domain: str, rows: list) -> None:
    name = f"enum_{domain}"
    sequence = sa.Sequence(f"seq_{name}")
    postgres = op.get_bind().dialect.name == "postgresql"
    if postgres:
        op.execute(CreateSequence(sequence))
    op.create_table(
        name,
        sa.Column(f"id_{name}", KEY, primary_key=True, autoincrement=False),
        sa.Column("code", sa.String(40), nullable=False, unique=True),
        sa.Column("description", sa.String(200), nullable=False),
        sa.Column("description_it", sa.String(200), nullable=False),
        sa.Column("description_en", sa.String(200), nullable=False),
        sa.Column("valid_from", sa.Date(), nullable=False),
        sa.Column("valid_to", sa.Date()),
        sa.Column("created_by", sa.String(200), nullable=False),
        sa.Column("updated_by", sa.String(200), nullable=False),
    )
    columns = [
        "code",
        "description",
        "description_it",
        "description_en",
        "valid_from",
        "created_by",
        "updated_by",
    ]
    table = _table(name, f"id_{name}", *columns)
    for code, english, italian in rows:
        since = sa.literal(VALID_FROM, sa.Date())  # typed, as SQLite needs
        values = [code, english, italian, english, since] + ["system:migration"] * 2
        row = dict(zip(columns, values, strict=True))
        if postgres:  # SQLite numbers the rows by itself
            row[f"id_{name}"] = sequence.next_value()
        op.execute(table.insert().values(row))


def _by_table() -> dict[str, list]:
    tables: dict[str, list] = {}
    for table, *field in FIELDS:
        tables.setdefault(table, []).append(field)
    return tables


def _renamed(table: str, columns: list[str]) -> list[str]:
    names = {column: f"id_enum_{domain}" for t, column, domain, *_ in FIELDS if t == table}
    return [names.get(column, column) for column in columns]


def _drop_named(batch, table: str) -> None:
    for t, unique, name, _ in NAMED:
        if t != table:
            continue
        if unique:
            batch.drop_constraint(name, type_="unique")
        else:
            batch.drop_index(name)


def _create_named(batch, table: str, columns_of) -> None:
    for t, unique, name, columns in NAMED:
        if t != table:
            continue
        if unique:
            batch.create_unique_constraint(name, columns_of(t, columns))
        else:
            batch.create_index(name, columns_of(t, columns))


def upgrade() -> None:
    schema = SCHEMA if op.get_bind().dialect.name == "postgresql" else None
    for domain, rows in DOMAINS.items():
        _create_domain(domain, rows)
    for table, column, domain, *_ in FIELDS:
        key = f"id_enum_{domain}"
        new = sa.Column(key, KEY, nullable=True)
        op.add_column(table, new, schema=schema)
        row, found = _table(table, column, key), _table(f"enum_{domain}", key, "code")
        value = sa.select(found.c[key]).where(found.c.code == row.c[column]).scalar_subquery()
        op.execute(row.update().values({key: value}))
        lost = sa.select(sa.func.count()).where(row.c[column].is_not(None), row.c[key].is_(None))
        if count := op.get_bind().execute(lost).scalar():
            raise RuntimeError(f"{table}.{column}: {count} rows hold a value outside {domain}")
    for table, fields in _by_table().items():
        with op.batch_alter_table(table, schema=schema) as batch:
            _drop_named(batch, table)
            for column, domain, _, nullable, _ in fields:
                key = f"id_enum_{domain}"
                if not nullable:
                    batch.alter_column(key, existing_type=KEY, nullable=False)
                batch.create_foreign_key(
                    f"fk_{table}_{key}", f"enum_{domain}", [key], [key], referent_schema=schema
                )
                batch.drop_column(column)
            _create_named(batch, table, _renamed)


def downgrade() -> None:
    schema = SCHEMA if op.get_bind().dialect.name == "postgresql" else None
    for table, column, domain, length, _, default in FIELDS:
        key = f"id_enum_{domain}"
        new = sa.Column(column, sa.String(length), nullable=True, server_default=default)
        op.add_column(table, new, schema=schema)
        row, found = _table(table, column, key), _table(f"enum_{domain}", key, "code")
        value = sa.select(found.c.code).where(found.c[key] == row.c[key]).scalar_subquery()
        op.execute(row.update().values({column: value}))
    for table, fields in _by_table().items():
        with op.batch_alter_table(table, schema=schema) as batch:
            _drop_named(batch, table)
            for column, domain, length, nullable, _ in fields:
                if not nullable:
                    batch.alter_column(column, existing_type=sa.String(length), nullable=False)
                batch.drop_column(f"id_enum_{domain}")
            _create_named(batch, table, lambda _, columns: columns)
    for domain in DOMAINS:
        op.drop_table(f"enum_{domain}")
        if op.get_bind().dialect.name == "postgresql":
            op.execute(DropSequence(sa.Sequence(f"seq_enum_{domain}")))
