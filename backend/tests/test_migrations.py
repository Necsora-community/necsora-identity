from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, text

from necsora_identity import SCHEMA
from necsora_identity.db import MIGRATIONS_DIR, make_engine, run_migrations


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
    assert version == "0013"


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
