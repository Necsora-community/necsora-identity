"""Table rules: sequence primary keys and authorship

Every table gets the primary key id_<table> from a sequence, created_by and updated_by.
Foreign keys reference that primary key and have its name; the identifiers the API speaks of
stay in their own columns. Former composite keys become unique constraints. The tables are
rebuilt and keep their rows, so that the same steps work on PostgreSQL and SQLite.

Revision ID: 0014
Revises: 0013
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.schema import CreateSequence, DropSequence

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None

# new name of a column -> old name, where they differ
RENAMED = {
    "users": {"user_id": "id"},
    "agent_clients": {"agent_client_id": "id"},
    "groups": {"group_id": "id"},
    "roles": {"role_id": "id"},
    "profiles": {"profile_id": "id"},
    "menu_items": {"menu_item_id": "id"},
    "outbox": {"event_id": "id"},
    "usage_calls": {"call_id": "id"},
}
# foreign key -> (referenced table, its public column, former column holding that value)
REFS = {
    "agent_clients": {"id_users": ("users", "user_id", "owner_user_id")},
    "group_members": {"id_groups": ("groups", "group_id", "group_id")},
    "role_permissions": {"id_roles": ("roles", "role_id", "role_id")},
    "role_assignments": {"id_roles": ("roles", "role_id", "role_id")},
    "profile_roles": {
        "id_profiles": ("profiles", "profile_id", "profile_id"),
        "id_roles": ("roles", "role_id", "role_id"),
    },
    "profile_assignments": {"id_profiles": ("profiles", "profile_id", "profile_id")},
    "group_inheritances": {
        "id_groups": ("groups", "group_id", "group_id"),
        "id_groups_inherited": ("groups", "group_id", "inherited_group_id"),
    },
    "menu_items": {"id_menu_items_parent": ("menu_items", "menu_item_id", "parent_id")},
    "menu_item_roles": {
        "id_menu_items": ("menu_items", "menu_item_id", "menu_item_id"),
        "id_roles": ("roles", "role_id", "role_id"),
    },
}

OLD = {
    "groups": lambda: [
        sa.Column("id", sa.String(26), nullable=False),
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("name_key", sa.String(300), nullable=False),
        sa.Column("valid_from", sa.Date(), nullable=False),
        sa.Column("valid_to", sa.Date(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("module", sa.String(64), nullable=False, server_default=sa.text("''")),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("customer_id", "tenant_id", "module", "name_key", name="uq_group_name"),
    ],
    "menu_items": lambda: [
        sa.Column("id", sa.String(26), nullable=False),
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False),
        sa.Column("parent_id", sa.String(26), nullable=True),
        sa.Column("description", sa.String(200), nullable=False),
        sa.Column("notes", sa.String(2000), nullable=True),
        sa.Column("url", sa.String(2000), nullable=True),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("default_key", sa.String(64), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["parent_id"], ["menu_items.id"]),
    ],
    "module_installations": lambda: [
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False),
        sa.Column("version", sa.String(64), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("installed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("customer_id", "tenant_id"),
    ],
    "outbox": lambda: [
        sa.Column("id", sa.String(26), nullable=False),
        sa.Column("type", sa.String(200), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default=sa.text("'0'")),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    ],
    "permissions": lambda: [
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False),
        sa.Column("module", sa.String(64), nullable=False),
        sa.Column("kind", sa.String(8), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("scope", sa.String(100), nullable=False),
        sa.PrimaryKeyConstraint("customer_id", "tenant_id", "module", "kind", "name"),
    ],
    "processed_events": lambda: [
        sa.Column("event_id", sa.String(64), nullable=False),
        sa.Column("consumer", sa.String(200), nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("event_id", "consumer"),
    ],
    "profiles": lambda: [
        sa.Column("id", sa.String(26), nullable=False),
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("name_key", sa.String(300), nullable=False),
        sa.Column("valid_from", sa.Date(), nullable=False),
        sa.Column("valid_to", sa.Date(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("customer_id", "tenant_id", "name_key", name="uq_profile_name"),
    ],
    "roles": lambda: [
        sa.Column("id", sa.String(26), nullable=False),
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False),
        sa.Column("module", sa.String(64), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("name_key", sa.String(300), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("customer_id", "tenant_id", "module", "name_key", name="uq_role_name"),
    ],
    "usage_calls": lambda: [
        sa.Column("id", sa.String(26), nullable=False),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False),
        sa.Column("subject", sa.String(200), nullable=False),
        sa.Column("actor", sa.String(200), nullable=True),
        sa.Column("method", sa.String(10), nullable=False),
        sa.Column("operation", sa.String(200), nullable=False),
        sa.Column("path", sa.String(400), nullable=False),
        sa.Column("status", sa.Integer(), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column("correlation_id", sa.String(128), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    ],
    "usage_hourly": lambda: [
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False),
        sa.Column("hour", sa.DateTime(timezone=True), nullable=False),
        sa.Column("operation", sa.String(200), nullable=False),
        sa.Column("requests", sa.Integer(), nullable=False),
        sa.Column("errors", sa.Integer(), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("customer_id", "tenant_id", "hour", "operation"),
    ],
    "users": lambda: [
        sa.Column("id", sa.String(26), nullable=False),
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("display_name", sa.String(200), nullable=False),
        sa.Column("external_subject", sa.String(200), nullable=True),
        sa.Column("status", sa.String(12), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deactivated_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("customer_id", "tenant_id", "email", name="uq_user_email"),
        sa.UniqueConstraint("customer_id", "tenant_id", "external_subject", name="uq_user_subject"),
    ],
    "agent_clients": lambda: [
        sa.Column("id", sa.String(26), nullable=False),
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False),
        sa.Column("owner_user_id", sa.String(26), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("scopes", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(12), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["owner_user_id"], ["users.id"]),
        sa.UniqueConstraint("customer_id", "tenant_id", "name", name="uq_agent_client_name"),
    ],
    "group_inheritances": lambda: [
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False),
        sa.Column("group_id", sa.String(26), nullable=False),
        sa.Column("inherited_group_id", sa.String(26), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("customer_id", "tenant_id", "group_id", "inherited_group_id"),
        sa.ForeignKeyConstraint(["group_id"], ["groups.id"]),
        sa.ForeignKeyConstraint(["inherited_group_id"], ["groups.id"]),
    ],
    "group_members": lambda: [
        sa.Column("group_id", sa.String(26), nullable=False),
        sa.Column("member_id", sa.String(26), nullable=False),
        sa.Column("member_type", sa.String(5), nullable=False),
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False),
        sa.Column("added_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("group_id", "member_id"),
        sa.ForeignKeyConstraint(["group_id"], ["groups.id"]),
    ],
    "menu_item_roles": lambda: [
        sa.Column("menu_item_id", sa.String(26), nullable=False),
        sa.Column("role_id", sa.String(26), nullable=False),
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False),
        sa.PrimaryKeyConstraint("menu_item_id", "role_id"),
        sa.ForeignKeyConstraint(["menu_item_id"], ["menu_items.id"]),
        sa.ForeignKeyConstraint(["role_id"], ["roles.id"]),
    ],
    "profile_assignments": lambda: [
        sa.Column("profile_id", sa.String(26), nullable=False),
        sa.Column("subject_id", sa.String(26), nullable=False),
        sa.Column("subject_type", sa.String(5), nullable=False),
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("profile_id", "subject_id"),
        sa.ForeignKeyConstraint(["profile_id"], ["profiles.id"]),
    ],
    "profile_roles": lambda: [
        sa.Column("profile_id", sa.String(26), nullable=False),
        sa.Column("role_id", sa.String(26), nullable=False),
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False),
        sa.PrimaryKeyConstraint("profile_id", "role_id"),
        sa.ForeignKeyConstraint(["profile_id"], ["profiles.id"]),
        sa.ForeignKeyConstraint(["role_id"], ["roles.id"]),
    ],
    "role_assignments": lambda: [
        sa.Column("role_id", sa.String(26), nullable=False),
        sa.Column("subject_id", sa.String(26), nullable=False),
        sa.Column("subject_type", sa.String(5), nullable=False),
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("role_id", "subject_id"),
        sa.ForeignKeyConstraint(["role_id"], ["roles.id"]),
    ],
    "role_permissions": lambda: [
        sa.Column("role_id", sa.String(26), nullable=False),
        sa.Column("module", sa.String(64), nullable=False),
        sa.Column("kind", sa.String(8), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False),
        sa.PrimaryKeyConstraint("role_id", "module", "kind", "name"),
        sa.ForeignKeyConstraint(["role_id"], ["roles.id"]),
    ],
}
OLD_INDEXES = [
    ("ix_groups_tenant", "groups", ["customer_id", "tenant_id", "id"], False),
    ("ix_menu_items_parent", "menu_items", ["customer_id", "tenant_id", "parent_id"], False),
    ("uq_menu_items_default", "menu_items", ["customer_id", "tenant_id", "default_key"], True),
    ("ix_outbox_unpublished", "outbox", ["published_at", "id"], False),
    ("ix_profiles_tenant", "profiles", ["customer_id", "tenant_id", "id"], False),
    ("ix_roles_tenant", "roles", ["customer_id", "tenant_id", "id"], False),
    ("ix_usage_calls_at", "usage_calls", ["at"], False),
    ("ix_usage_calls_customer_id_id", "usage_calls", ["customer_id", "id"], False),
    ("ix_users_tenant", "users", ["customer_id", "tenant_id", "id"], False),
    ("ix_agent_clients_owner_user_id", "agent_clients", ["owner_user_id"], False),
    ("ix_agent_clients_tenant", "agent_clients", ["customer_id", "tenant_id", "id"], False),
    (
        "ix_group_inheritances_inherited",
        "group_inheritances",
        ["customer_id", "tenant_id", "inherited_group_id"],
        False,
    ),
    (
        "ix_group_members_member",
        "group_members",
        ["customer_id", "tenant_id", "member_id", "group_id"],
        False,
    ),
    ("ix_menu_item_roles_role", "menu_item_roles", ["role_id"], False),
    (
        "ix_profile_assignments_subject",
        "profile_assignments",
        ["customer_id", "tenant_id", "subject_id"],
        False,
    ),
    ("ix_profile_roles_role", "profile_roles", ["role_id"], False),
    (
        "ix_role_assignments_subject",
        "role_assignments",
        ["customer_id", "tenant_id", "subject_id"],
        False,
    ),
]

NEW = {
    "groups": lambda: [
        sa.Column(
            "id_groups",
            sa.BigInteger().with_variant(sa.Integer, "sqlite"),
            primary_key=True,
            autoincrement=False,
        ),
        sa.Column("group_id", sa.String(26), nullable=False),
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("name_key", sa.String(300), nullable=False),
        sa.Column("module", sa.String(64), nullable=False, server_default=sa.text("''")),
        sa.Column("valid_from", sa.Date(), nullable=False),
        sa.Column("valid_to", sa.Date(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.String(200), nullable=False),
        sa.Column("updated_by", sa.String(200), nullable=False),
        sa.UniqueConstraint("customer_id", "tenant_id", "module", "name_key", name="uq_group_name"),
        sa.UniqueConstraint("group_id", name="uq_groups_group_id"),
    ],
    "menu_items": lambda: [
        sa.Column(
            "id_menu_items",
            sa.BigInteger().with_variant(sa.Integer, "sqlite"),
            primary_key=True,
            autoincrement=False,
        ),
        sa.Column("menu_item_id", sa.String(26), nullable=False),
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False),
        sa.Column(
            "id_menu_items_parent",
            sa.BigInteger().with_variant(sa.Integer, "sqlite"),
            nullable=True,
        ),
        sa.Column("description", sa.String(200), nullable=False),
        sa.Column("notes", sa.String(2000), nullable=True),
        sa.Column("url", sa.String(2000), nullable=True),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("default_key", sa.String(64), nullable=True),
        sa.Column("created_by", sa.String(200), nullable=False),
        sa.Column("updated_by", sa.String(200), nullable=False),
        sa.ForeignKeyConstraint(["id_menu_items_parent"], ["menu_items.id_menu_items"]),
        sa.UniqueConstraint("menu_item_id", name="uq_menu_items_menu_item_id"),
    ],
    "module_installations": lambda: [
        sa.Column(
            "id_module_installations",
            sa.BigInteger().with_variant(sa.Integer, "sqlite"),
            primary_key=True,
            autoincrement=False,
        ),
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False),
        sa.Column("version", sa.String(64), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("installed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.String(200), nullable=False),
        sa.Column("updated_by", sa.String(200), nullable=False),
        sa.UniqueConstraint("customer_id", "tenant_id", name="uq_module_installations"),
    ],
    "outbox": lambda: [
        sa.Column(
            "id_outbox",
            sa.BigInteger().with_variant(sa.Integer, "sqlite"),
            primary_key=True,
            autoincrement=False,
        ),
        sa.Column("event_id", sa.String(26), nullable=False),
        sa.Column("type", sa.String(200), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default=sa.text("'0'")),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("created_by", sa.String(200), nullable=False),
        sa.Column("updated_by", sa.String(200), nullable=False),
        sa.UniqueConstraint("event_id", name="uq_outbox"),
    ],
    "permissions": lambda: [
        sa.Column(
            "id_permissions",
            sa.BigInteger().with_variant(sa.Integer, "sqlite"),
            primary_key=True,
            autoincrement=False,
        ),
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False),
        sa.Column("module", sa.String(64), nullable=False),
        sa.Column("kind", sa.String(8), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("scope", sa.String(100), nullable=False),
        sa.Column("created_by", sa.String(200), nullable=False),
        sa.Column("updated_by", sa.String(200), nullable=False),
        sa.UniqueConstraint(
            "customer_id", "tenant_id", "module", "kind", "name", name="uq_permissions"
        ),
    ],
    "processed_events": lambda: [
        sa.Column(
            "id_processed_events",
            sa.BigInteger().with_variant(sa.Integer, "sqlite"),
            primary_key=True,
            autoincrement=False,
        ),
        sa.Column("event_id", sa.String(64), nullable=False),
        sa.Column("consumer", sa.String(200), nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.String(200), nullable=False),
        sa.Column("updated_by", sa.String(200), nullable=False),
        sa.UniqueConstraint("event_id", "consumer", name="uq_processed_events"),
    ],
    "profiles": lambda: [
        sa.Column(
            "id_profiles",
            sa.BigInteger().with_variant(sa.Integer, "sqlite"),
            primary_key=True,
            autoincrement=False,
        ),
        sa.Column("profile_id", sa.String(26), nullable=False),
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("name_key", sa.String(300), nullable=False),
        sa.Column("valid_from", sa.Date(), nullable=False),
        sa.Column("valid_to", sa.Date(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.String(200), nullable=False),
        sa.Column("updated_by", sa.String(200), nullable=False),
        sa.UniqueConstraint("customer_id", "tenant_id", "name_key", name="uq_profile_name"),
        sa.UniqueConstraint("profile_id", name="uq_profiles_profile_id"),
    ],
    "roles": lambda: [
        sa.Column(
            "id_roles",
            sa.BigInteger().with_variant(sa.Integer, "sqlite"),
            primary_key=True,
            autoincrement=False,
        ),
        sa.Column("role_id", sa.String(26), nullable=False),
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False),
        sa.Column("module", sa.String(64), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("name_key", sa.String(300), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.String(200), nullable=False),
        sa.Column("updated_by", sa.String(200), nullable=False),
        sa.UniqueConstraint("customer_id", "tenant_id", "module", "name_key", name="uq_role_name"),
        sa.UniqueConstraint("role_id", name="uq_roles_role_id"),
    ],
    "usage_calls": lambda: [
        sa.Column(
            "id_usage_calls",
            sa.BigInteger().with_variant(sa.Integer, "sqlite"),
            primary_key=True,
            autoincrement=False,
        ),
        sa.Column("call_id", sa.String(26), nullable=False),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False),
        sa.Column("subject", sa.String(200), nullable=False),
        sa.Column("actor", sa.String(200), nullable=True),
        sa.Column("method", sa.String(10), nullable=False),
        sa.Column("operation", sa.String(200), nullable=False),
        sa.Column("path", sa.String(400), nullable=False),
        sa.Column("status", sa.Integer(), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column("correlation_id", sa.String(128), nullable=True),
        sa.Column("created_by", sa.String(200), nullable=False),
        sa.Column("updated_by", sa.String(200), nullable=False),
        sa.UniqueConstraint("call_id", name="uq_usage_calls"),
    ],
    "usage_hourly": lambda: [
        sa.Column(
            "id_usage_hourly",
            sa.BigInteger().with_variant(sa.Integer, "sqlite"),
            primary_key=True,
            autoincrement=False,
        ),
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False),
        sa.Column("hour", sa.DateTime(timezone=True), nullable=False),
        sa.Column("operation", sa.String(200), nullable=False),
        sa.Column("requests", sa.Integer(), nullable=False),
        sa.Column("errors", sa.Integer(), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column("created_by", sa.String(200), nullable=False),
        sa.Column("updated_by", sa.String(200), nullable=False),
        sa.UniqueConstraint(
            "customer_id", "tenant_id", "hour", "operation", name="uq_usage_hourly"
        ),
    ],
    "users": lambda: [
        sa.Column(
            "id_users",
            sa.BigInteger().with_variant(sa.Integer, "sqlite"),
            primary_key=True,
            autoincrement=False,
        ),
        sa.Column("user_id", sa.String(26), nullable=False),
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("display_name", sa.String(200), nullable=False),
        sa.Column("external_subject", sa.String(200), nullable=True),
        sa.Column("status", sa.String(12), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deactivated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by", sa.String(200), nullable=False),
        sa.Column("updated_by", sa.String(200), nullable=False),
        sa.UniqueConstraint("customer_id", "tenant_id", "email", name="uq_user_email"),
        sa.UniqueConstraint("customer_id", "tenant_id", "external_subject", name="uq_user_subject"),
        sa.UniqueConstraint("user_id", name="uq_users_user_id"),
    ],
    "agent_clients": lambda: [
        sa.Column(
            "id_agent_clients",
            sa.BigInteger().with_variant(sa.Integer, "sqlite"),
            primary_key=True,
            autoincrement=False,
        ),
        sa.Column("agent_client_id", sa.String(26), nullable=False),
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False),
        sa.Column("id_users", sa.BigInteger().with_variant(sa.Integer, "sqlite"), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("scopes", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(12), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by", sa.String(200), nullable=False),
        sa.Column("updated_by", sa.String(200), nullable=False),
        sa.ForeignKeyConstraint(["id_users"], ["users.id_users"]),
        sa.UniqueConstraint("customer_id", "tenant_id", "name", name="uq_agent_client_name"),
        sa.UniqueConstraint("agent_client_id", name="uq_agent_clients_agent_client_id"),
    ],
    "group_inheritances": lambda: [
        sa.Column(
            "id_group_inheritances",
            sa.BigInteger().with_variant(sa.Integer, "sqlite"),
            primary_key=True,
            autoincrement=False,
        ),
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False),
        sa.Column("id_groups", sa.BigInteger().with_variant(sa.Integer, "sqlite"), nullable=False),
        sa.Column(
            "id_groups_inherited",
            sa.BigInteger().with_variant(sa.Integer, "sqlite"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.String(200), nullable=False),
        sa.Column("updated_by", sa.String(200), nullable=False),
        sa.ForeignKeyConstraint(["id_groups"], ["groups.id_groups"]),
        sa.ForeignKeyConstraint(["id_groups_inherited"], ["groups.id_groups"]),
        sa.UniqueConstraint(
            "customer_id",
            "tenant_id",
            "id_groups",
            "id_groups_inherited",
            name="uq_group_inheritances",
        ),
    ],
    "group_members": lambda: [
        sa.Column(
            "id_group_members",
            sa.BigInteger().with_variant(sa.Integer, "sqlite"),
            primary_key=True,
            autoincrement=False,
        ),
        sa.Column("id_groups", sa.BigInteger().with_variant(sa.Integer, "sqlite"), nullable=False),
        sa.Column("member_id", sa.String(26), nullable=False),
        sa.Column("member_type", sa.String(5), nullable=False),
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False),
        sa.Column("added_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.String(200), nullable=False),
        sa.Column("updated_by", sa.String(200), nullable=False),
        sa.ForeignKeyConstraint(["id_groups"], ["groups.id_groups"]),
        sa.UniqueConstraint("id_groups", "member_id", name="uq_group_members"),
    ],
    "menu_item_roles": lambda: [
        sa.Column(
            "id_menu_item_roles",
            sa.BigInteger().with_variant(sa.Integer, "sqlite"),
            primary_key=True,
            autoincrement=False,
        ),
        sa.Column(
            "id_menu_items", sa.BigInteger().with_variant(sa.Integer, "sqlite"), nullable=False
        ),
        sa.Column("id_roles", sa.BigInteger().with_variant(sa.Integer, "sqlite"), nullable=False),
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False),
        sa.Column("created_by", sa.String(200), nullable=False),
        sa.Column("updated_by", sa.String(200), nullable=False),
        sa.ForeignKeyConstraint(["id_menu_items"], ["menu_items.id_menu_items"]),
        sa.ForeignKeyConstraint(["id_roles"], ["roles.id_roles"]),
        sa.UniqueConstraint("id_menu_items", "id_roles", name="uq_menu_item_roles"),
    ],
    "profile_assignments": lambda: [
        sa.Column(
            "id_profile_assignments",
            sa.BigInteger().with_variant(sa.Integer, "sqlite"),
            primary_key=True,
            autoincrement=False,
        ),
        sa.Column(
            "id_profiles", sa.BigInteger().with_variant(sa.Integer, "sqlite"), nullable=False
        ),
        sa.Column("subject_id", sa.String(26), nullable=False),
        sa.Column("subject_type", sa.String(5), nullable=False),
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.String(200), nullable=False),
        sa.Column("updated_by", sa.String(200), nullable=False),
        sa.ForeignKeyConstraint(["id_profiles"], ["profiles.id_profiles"]),
        sa.UniqueConstraint("id_profiles", "subject_id", name="uq_profile_assignments"),
    ],
    "profile_roles": lambda: [
        sa.Column(
            "id_profile_roles",
            sa.BigInteger().with_variant(sa.Integer, "sqlite"),
            primary_key=True,
            autoincrement=False,
        ),
        sa.Column(
            "id_profiles", sa.BigInteger().with_variant(sa.Integer, "sqlite"), nullable=False
        ),
        sa.Column("id_roles", sa.BigInteger().with_variant(sa.Integer, "sqlite"), nullable=False),
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False),
        sa.Column("created_by", sa.String(200), nullable=False),
        sa.Column("updated_by", sa.String(200), nullable=False),
        sa.ForeignKeyConstraint(["id_profiles"], ["profiles.id_profiles"]),
        sa.ForeignKeyConstraint(["id_roles"], ["roles.id_roles"]),
        sa.UniqueConstraint("id_profiles", "id_roles", name="uq_profile_roles"),
    ],
    "role_assignments": lambda: [
        sa.Column(
            "id_role_assignments",
            sa.BigInteger().with_variant(sa.Integer, "sqlite"),
            primary_key=True,
            autoincrement=False,
        ),
        sa.Column("id_roles", sa.BigInteger().with_variant(sa.Integer, "sqlite"), nullable=False),
        sa.Column("subject_id", sa.String(26), nullable=False),
        sa.Column("subject_type", sa.String(5), nullable=False),
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.String(200), nullable=False),
        sa.Column("updated_by", sa.String(200), nullable=False),
        sa.ForeignKeyConstraint(["id_roles"], ["roles.id_roles"]),
        sa.UniqueConstraint("id_roles", "subject_id", name="uq_role_assignments"),
    ],
    "role_permissions": lambda: [
        sa.Column(
            "id_role_permissions",
            sa.BigInteger().with_variant(sa.Integer, "sqlite"),
            primary_key=True,
            autoincrement=False,
        ),
        sa.Column("id_roles", sa.BigInteger().with_variant(sa.Integer, "sqlite"), nullable=False),
        sa.Column("module", sa.String(64), nullable=False),
        sa.Column("kind", sa.String(8), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False),
        sa.Column("created_by", sa.String(200), nullable=False),
        sa.Column("updated_by", sa.String(200), nullable=False),
        sa.ForeignKeyConstraint(["id_roles"], ["roles.id_roles"]),
        sa.UniqueConstraint("id_roles", "module", "kind", "name", name="uq_role_permissions"),
    ],
}
NEW_INDEXES = [
    ("ix_groups_tenant", "groups", ["customer_id", "tenant_id", "group_id"], False),
    (
        "ix_menu_items_parent",
        "menu_items",
        ["customer_id", "tenant_id", "id_menu_items_parent"],
        False,
    ),
    ("uq_menu_items_default", "menu_items", ["customer_id", "tenant_id", "default_key"], True),
    ("ix_outbox_unpublished", "outbox", ["published_at", "event_id"], False),
    ("ix_profiles_tenant", "profiles", ["customer_id", "tenant_id", "profile_id"], False),
    ("ix_roles_tenant", "roles", ["customer_id", "tenant_id", "role_id"], False),
    ("ix_usage_calls_at", "usage_calls", ["at"], False),
    ("ix_usage_calls_customer_id_call_id", "usage_calls", ["customer_id", "call_id"], False),
    ("ix_users_tenant", "users", ["customer_id", "tenant_id", "user_id"], False),
    ("ix_agent_clients_id_users", "agent_clients", ["id_users"], False),
    (
        "ix_agent_clients_tenant",
        "agent_clients",
        ["customer_id", "tenant_id", "agent_client_id"],
        False,
    ),
    (
        "ix_group_inheritances_inherited",
        "group_inheritances",
        ["customer_id", "tenant_id", "id_groups_inherited"],
        False,
    ),
    (
        "ix_group_members_member",
        "group_members",
        ["customer_id", "tenant_id", "member_id", "id_groups"],
        False,
    ),
    ("ix_menu_item_roles_role", "menu_item_roles", ["id_roles"], False),
    (
        "ix_profile_assignments_subject",
        "profile_assignments",
        ["customer_id", "tenant_id", "subject_id"],
        False,
    ),
    ("ix_profile_roles_role", "profile_roles", ["id_roles"], False),
    (
        "ix_role_assignments_subject",
        "role_assignments",
        ["customer_id", "tenant_id", "subject_id"],
        False,
    ),
]


def _table(name: str, columns: list[str]) -> sa.Table:
    # Table, not table(): only these are moved to the component schema
    return sa.Table(name, sa.MetaData(), *[sa.Column(column) for column in columns])


def _names(items: list) -> list[str]:
    return [item.name for item in items if isinstance(item, sa.Column)]


def _insert(target: sa.Table, values: dict) -> None:
    selected = sa.select(*values.values())
    op.execute(target.insert().from_select(list(values), selected, include_defaults=False))


def _set_aside(tables: dict) -> dict[str, list[str]]:
    """Copy every table to ``<name>_copy``, without constraints, and drop it."""
    kept = {}
    for name, definition in tables.items():
        columns = [c for c in definition() if isinstance(c, sa.Column)]
        kept[name] = [c.name for c in columns]
        op.create_table(f"{name}_copy", *[sa.Column(c.name, c.type) for c in columns])
        source = _table(name, kept[name])
        _insert(_table(f"{name}_copy", kept[name]), {n: source.c[n] for n in kept[name]})
    for name in reversed(list(tables)):  # the referencing tables first
        op.drop_table(name)
    return kept


def upgrade() -> None:
    postgres = op.get_bind().dialect.name == "postgresql"
    old_columns = _set_aside(OLD)
    for name, definition in NEW.items():
        items = definition()
        columns = _names(items)
        sequence = sa.Sequence(f"seq_{name}")
        if postgres:
            op.execute(CreateSequence(sequence))
        op.create_table(name, *items)
        source = _table(f"{name}_copy", old_columns[name])
        refs = REFS.get(name, {})
        values = {}
        for column in columns:
            if column == f"id_{name}":
                if postgres:  # SQLite numbers the rows by itself
                    values[column] = sequence.next_value()
            elif column in ("created_by", "updated_by"):  # not recorded until now
                values[column] = sa.literal("system:migration")
            elif column in refs:
                parent, public, old = refs[column]
                if parent != name:
                    found = _table(parent, [f"id_{parent}", public])
                    values[column] = (
                        sa.select(found.c[f"id_{parent}"])
                        .where(found.c[public] == source.c[old])
                        .scalar_subquery()
                    )
            else:
                values[column] = source.c[RENAMED.get(name, {}).get(column, column)]
        _insert(_table(name, list(values)), values)
        for column, (parent, public, old) in refs.items():
            if parent == name:  # a reference to the same table: set once all rows are in
                row = _table(name, [f"id_{name}", public, column])
                other = _table(name, [f"id_{name}", public]).alias("other")
                former = _table(f"{name}_copy", old_columns[name])
                key = RENAMED.get(name, {}).get(public, public)
                referenced = (
                    sa.select(other.c[f"id_{name}"])
                    .join(former, other.c[public] == former.c[old])
                    .where(former.c[key] == row.c[public])
                    .scalar_subquery()
                )
                op.execute(row.update().values({column: referenced}))
    for name in NEW:
        op.drop_table(f"{name}_copy")
    for index, table, columns, unique in NEW_INDEXES:
        op.create_index(index, table, columns, unique=unique)


def downgrade() -> None:
    new_columns = _set_aside(NEW)
    for name, definition in OLD.items():
        items = definition()
        op.create_table(name, *items)
        source = _table(f"{name}_copy", new_columns[name])
        renamed = {old: new for new, old in RENAMED.get(name, {}).items()}
        former = {
            old: (new, parent, public) for new, (parent, public, old) in REFS.get(name, {}).items()
        }
        values = {}
        for column in _names(items):
            if column in former:
                new, parent, public = former[column]
                found = _table(f"{parent}_copy", new_columns[parent]).alias("referenced")
                values[column] = (
                    sa.select(found.c[public])
                    .where(found.c[f"id_{parent}"] == source.c[new])
                    .scalar_subquery()
                )
            else:
                values[column] = source.c[renamed.get(column, column)]
        _insert(_table(name, list(values)), values)
    for name in OLD:
        op.drop_table(f"{name}_copy")
    if op.get_bind().dialect.name == "postgresql":
        for name in NEW:
            op.execute(DropSequence(sa.Sequence(f"seq_{name}")))
    for index, table, columns, unique in OLD_INDEXES:
        op.create_index(index, table, columns, unique=unique)
