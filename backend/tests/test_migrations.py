from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import inspect, text

from necsora_identity import SCHEMA
from necsora_identity.db import MIGRATIONS_DIR, make_engine, run_migrations
from necsora_identity.models import Base


def test_migrations_create_tables(client):
    tables = set(inspect(client.app.state.engine).get_table_names())
    assert {
        "users",
        "usage_hourly",
        "usage_calls",
        "module_installations",
        "agent_clients",
        "outbox",
        "processed_events",
        "groups",
        "group_members",
        "permissions",
        "roles",
        "role_permissions",
        "role_assignments",
        "profiles",
        "profile_roles",
        "profile_assignments",
        "group_inheritances",
        "menu_items",
        "menu_item_roles",
        "alembic_version",
    } <= tables


def test_migrations_are_idempotent(client):
    engine = client.app.state.engine
    run_migrations(engine)  # already applied at startup: must be a no-op
    with engine.connect() as connection:
        version = connection.execute(text("SELECT version_num FROM alembic_version")).scalar()
    assert version == "0014"


def test_dropping_the_fixed_roles_keeps_the_users(settings):
    engine = make_engine(settings.db_url, SCHEMA)
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS_DIR))
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "0008")
        connection.execute(
            text(
                "INSERT INTO users (id, customer_id, tenant_id, email, display_name, role,"
                " status, created_at) VALUES ('u1', 'c', 't', 'a@example.test', 'Ada', 'owner',"
                " 'active', '2026-01-01 00:00:00')"
            )
        )
    run_migrations(engine)
    with engine.connect() as connection:
        columns = {c["name"] for c in inspect(connection).get_columns("users")}
        assert "role" not in columns
        assert connection.execute(text("SELECT email FROM users")).scalar() == "a@example.test"
    engine.dispose()


def test_migrations_that_alter_tables_name_the_schema():
    """On Postgres ``ALTER TABLE`` does not follow the schema translation that creating and
    dropping tables do; SQLite, used here, has no schemas and cannot tell."""
    for path in (MIGRATIONS_DIR / "versions").glob("*.py"):
        for line in path.read_text(encoding="utf-8").splitlines():
            if "batch_alter_table(" in line or "op.add_column(" in line:
                assert "schema=" in line, f"{path.name}: {line.strip()}"


def test_the_migrated_schema_is_the_one_of_the_models(client):
    with client.app.state.engine.connect() as connection:
        assert compare_metadata(MigrationContext.configure(connection), Base.metadata) == []
    for name, table in Base.metadata.tables.items():
        assert [c.name for c in table.primary_key.columns] == [f"id_{name}"]
        assert {"created_by", "updated_by"} <= set(table.columns.keys())
        for key in table.foreign_keys:
            assert key.column.name == f"id_{key.column.table.name}"
            assert key.parent.name.startswith(key.column.name)


def test_references_survive_the_new_keys_and_go_back(settings):
    engine = make_engine(settings.db_url, SCHEMA)
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS_DIR))

    def migrate(step, revision):
        with engine.begin() as connection:
            config.attributes["connection"] = connection
            step(config, revision)

    def rows(query):
        with engine.connect() as connection:
            return [tuple(row) for row in connection.execute(text(query))]

    migrate(command.upgrade, "0013")
    item = (
        "INSERT INTO menu_items (id, customer_id, tenant_id, parent_id, description,"
        " position, created_at) VALUES "
    )
    with engine.begin() as connection:
        # the child is inserted first: the parent is found whatever the order
        connection.execute(text(item + "('m2', 'c', 't', NULL, 'child', 0, '2026-01-01')"))
        connection.execute(text(item + "('m1', 'c', 't', NULL, 'top', 0, '2026-01-01')"))
        connection.execute(text("UPDATE menu_items SET parent_id = 'm1' WHERE id = 'm2'"))

    migrate(command.upgrade, "head")
    query = (
        "SELECT child.menu_item_id, parent.menu_item_id, child.created_by FROM menu_items child"
        " JOIN menu_items parent ON child.id_menu_items_parent = parent.id_menu_items"
    )
    assert rows(query) == [("m2", "m1", "system:migration")]

    migrate(command.downgrade, "0013")
    query = "SELECT id, parent_id FROM menu_items ORDER BY id"
    assert rows(query) == [("m1", None), ("m2", "m1")]
    engine.dispose()


def test_rows_record_who_wrote_them(client, auth):
    body = {"email": "ada@example.test", "displayName": "Ada"}
    headers = auth(auth.ADMIN, subject="user:writer")
    assert client.post("/v1/tenants/t/users", json=body, headers=headers).status_code == 201
    with client.app.state.engine.connect() as connection:
        row = connection.execute(text("SELECT created_by, updated_by FROM users")).one()
    assert tuple(row) == ("user:writer", "user:writer")
