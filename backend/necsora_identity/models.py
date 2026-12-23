from datetime import UTC, datetime

from necsora_core import ModuleTables, UsageTables
from necsora_core.events import EventTables
from sqlalchemy import JSON, DateTime, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.engine import Dialect
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.types import TypeDecorator


class UTCDateTime(TypeDecorator[datetime]):
    """Timezone-aware datetime stored in UTC, returned as UTC on every database."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("Naive datetimes are not allowed; use datetime.now(UTC)")
        return value.astimezone(UTC)

    def process_result_value(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


class Base(DeclarativeBase):
    pass


# Outbox and processed-events tables, in the component schema (see migration 0002).
event_tables = EventTables(Base.metadata)
# Hourly usage and the call log, in the component schema (see migrations 0003 and 0004).
usage_tables = UsageTables(Base.metadata)
# Where the module is installed or was uninstalled (migration 0005).
module_tables = ModuleTables(Base.metadata)


ROLES = ("owner", "admin", "member", "viewer")
USER_STATUSES = ("active", "deactivated")
CLIENT_STATUSES = ("active", "revoked")

# Every row belongs to an application tenant of a customer: the customer comes from the token
# (the `tid` claim), the tenant from the path. They are always used together.


class User(Base):
    """A person in one tenant, with their role there.

    ``external_subject`` is the ``sub`` the external identity provider gives them. The same
    person can exist in several tenants: email and subject are unique per tenant."""

    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("customer_id", "tenant_id", "email", name="uq_user_email"),
        UniqueConstraint("customer_id", "tenant_id", "external_subject", name="uq_user_subject"),
        Index("ix_users_tenant", "customer_id", "tenant_id", "id"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True)
    customer_id: Mapped[str] = mapped_column(String(64))
    tenant_id: Mapped[str] = mapped_column(String(64))
    email: Mapped[str] = mapped_column(String(320))
    display_name: Mapped[str] = mapped_column(String(200))
    external_subject: Mapped[str | None] = mapped_column(String(200))
    role: Mapped[str] = mapped_column(String(10))  # ROLES
    status: Mapped[str] = mapped_column(String(12), default="active")  # USER_STATUSES
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())
    deactivated_at: Mapped[datetime | None] = mapped_column(UTCDateTime())


class AgentClient(Base):
    """An agent allowed to act in a tenant with the listed scopes, on behalf of a person.

    Credentials are not stored here: tokens come from the external identity provider.
    """

    __tablename__ = "agent_clients"
    __table_args__ = (
        UniqueConstraint("customer_id", "tenant_id", "name", name="uq_agent_client_name"),
        Index("ix_agent_clients_tenant", "customer_id", "tenant_id", "id"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True)
    customer_id: Mapped[str] = mapped_column(String(64))
    tenant_id: Mapped[str] = mapped_column(String(64))
    owner_user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(Text)
    scopes: Mapped[list[str]] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(12), default="active")  # CLIENT_STATUSES
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
