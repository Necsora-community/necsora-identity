from datetime import UTC, date, datetime

from necsora_core import ModuleTables, UsageTables
from necsora_core.events import EventTables
from sqlalchemy import (
    JSON,
    Date,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
)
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


USER_STATUSES = ("active", "deactivated")
CLIENT_STATUSES = ("active", "revoked")
MEMBER_TYPES = ("user", "agent")

# Every row belongs to an application tenant of a customer: the customer comes from the token
# (the `tid` claim), the tenant from the path. They are always used together.


class User(Base):
    """A person in one tenant.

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


class Group(Base):
    """A set of users and agents of a tenant, valid from a day to an optional last day."""

    __tablename__ = "groups"
    __table_args__ = (
        UniqueConstraint("customer_id", "tenant_id", "module", "name_key", name="uq_group_name"),
        Index("ix_groups_tenant", "customer_id", "tenant_id", "id"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True)
    customer_id: Mapped[str] = mapped_column(String(64))
    tenant_id: Mapped[str] = mapped_column(String(64))
    name: Mapped[str] = mapped_column(String(100))
    name_key: Mapped[str] = mapped_column(String(300))  # name, case-folded
    # The module that declared a predefined group; empty for ordinary groups.
    module: Mapped[str] = mapped_column(String(64), default="")
    valid_from: Mapped[date] = mapped_column(Date)
    valid_to: Mapped[date | None] = mapped_column(Date)  # included
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())

    @property
    def predefined(self) -> bool:
        return bool(self.module)


class GroupMember(Base):
    """A user or an agent in a group."""

    __tablename__ = "group_members"
    __table_args__ = (
        Index("ix_group_members_member", "customer_id", "tenant_id", "member_id", "group_id"),
    )

    group_id: Mapped[str] = mapped_column(ForeignKey("groups.id"), primary_key=True)
    member_id: Mapped[str] = mapped_column(String(26), primary_key=True)
    member_type: Mapped[str] = mapped_column(String(5))  # MEMBER_TYPES
    customer_id: Mapped[str] = mapped_column(String(64))
    tenant_id: Mapped[str] = mapped_column(String(64))
    added_at: Mapped[datetime] = mapped_column(UTCDateTime())


class Permission(Base):
    """A function or a type of data that a module declared in a tenant."""

    __tablename__ = "permissions"

    customer_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    module: Mapped[str] = mapped_column(String(64), primary_key=True)
    kind: Mapped[str] = mapped_column(String(8), primary_key=True)  # function or data
    name: Mapped[str] = mapped_column(String(100), primary_key=True)
    scope: Mapped[str] = mapped_column(String(100))  # the scope an agent needs


class Role(Base):
    """A set of permissions of a tenant."""

    __tablename__ = "roles"
    __table_args__ = (
        UniqueConstraint("customer_id", "tenant_id", "module", "name_key", name="uq_role_name"),
        Index("ix_roles_tenant", "customer_id", "tenant_id", "id"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True)
    customer_id: Mapped[str] = mapped_column(String(64))
    tenant_id: Mapped[str] = mapped_column(String(64))
    # The module that declared a predefined role; empty for the tenant's own.
    module: Mapped[str] = mapped_column(String(64), default="")
    name: Mapped[str] = mapped_column(String(100))
    name_key: Mapped[str] = mapped_column(String(300))  # name, case-folded
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())


class RolePermission(Base):
    """A permission a role names. It grants nothing while no module declares it."""

    __tablename__ = "role_permissions"

    role_id: Mapped[str] = mapped_column(ForeignKey("roles.id"), primary_key=True)
    module: Mapped[str] = mapped_column(String(64), primary_key=True)
    kind: Mapped[str] = mapped_column(String(8), primary_key=True)
    name: Mapped[str] = mapped_column(String(100), primary_key=True)
    customer_id: Mapped[str] = mapped_column(String(64))
    tenant_id: Mapped[str] = mapped_column(String(64))


class RoleAssignment(Base):
    """A role given to a user, an agent or a group."""

    __tablename__ = "role_assignments"
    __table_args__ = (
        Index("ix_role_assignments_subject", "customer_id", "tenant_id", "subject_id"),
    )

    role_id: Mapped[str] = mapped_column(ForeignKey("roles.id"), primary_key=True)
    subject_id: Mapped[str] = mapped_column(String(26), primary_key=True)
    subject_type: Mapped[str] = mapped_column(String(5))  # user, agent or group
    customer_id: Mapped[str] = mapped_column(String(64))
    tenant_id: Mapped[str] = mapped_column(String(64))
    assigned_at: Mapped[datetime] = mapped_column(UTCDateTime())


class Profile(Base):
    """A set of roles, valid from a day to an optional last day."""

    __tablename__ = "profiles"
    __table_args__ = (
        UniqueConstraint("customer_id", "tenant_id", "name_key", name="uq_profile_name"),
        Index("ix_profiles_tenant", "customer_id", "tenant_id", "id"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True)
    customer_id: Mapped[str] = mapped_column(String(64))
    tenant_id: Mapped[str] = mapped_column(String(64))
    name: Mapped[str] = mapped_column(String(100))
    name_key: Mapped[str] = mapped_column(String(300))  # name, case-folded
    valid_from: Mapped[date] = mapped_column(Date)
    valid_to: Mapped[date | None] = mapped_column(Date)  # included
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())


class ProfileRole(Base):
    __tablename__ = "profile_roles"
    __table_args__ = (Index("ix_profile_roles_role", "role_id"),)

    profile_id: Mapped[str] = mapped_column(ForeignKey("profiles.id"), primary_key=True)
    role_id: Mapped[str] = mapped_column(ForeignKey("roles.id"), primary_key=True)
    customer_id: Mapped[str] = mapped_column(String(64))
    tenant_id: Mapped[str] = mapped_column(String(64))


class ProfileAssignment(Base):
    """A profile given to a user, an agent or a group."""

    __tablename__ = "profile_assignments"
    __table_args__ = (
        Index("ix_profile_assignments_subject", "customer_id", "tenant_id", "subject_id"),
    )

    profile_id: Mapped[str] = mapped_column(ForeignKey("profiles.id"), primary_key=True)
    subject_id: Mapped[str] = mapped_column(String(26), primary_key=True)
    subject_type: Mapped[str] = mapped_column(String(5))  # user, agent or group
    customer_id: Mapped[str] = mapped_column(String(64))
    tenant_id: Mapped[str] = mapped_column(String(64))
    assigned_at: Mapped[datetime] = mapped_column(UTCDateTime())


class GroupInheritance(Base):
    """``group_id`` inherits from ``inherited_group_id``: members of the first are members of
    the second."""

    __tablename__ = "group_inheritances"
    __table_args__ = (
        Index("ix_group_inheritances_inherited", "customer_id", "tenant_id", "inherited_group_id"),
    )

    customer_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    group_id: Mapped[str] = mapped_column(ForeignKey("groups.id"), primary_key=True)
    inherited_group_id: Mapped[str] = mapped_column(ForeignKey("groups.id"), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())


class MenuItem(Base):
    """A node of a tenant's menu."""

    __tablename__ = "menu_items"
    __table_args__ = (
        Index("ix_menu_items_parent", "customer_id", "tenant_id", "parent_id"),
        Index("uq_menu_items_default", "customer_id", "tenant_id", "default_key", unique=True),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True)
    customer_id: Mapped[str] = mapped_column(String(64))
    tenant_id: Mapped[str] = mapped_column(String(64))
    parent_id: Mapped[str | None] = mapped_column(ForeignKey("menu_items.id"))  # None: top level
    description: Mapped[str] = mapped_column(String(200))
    notes: Mapped[str | None] = mapped_column(String(2000))
    url: Mapped[str | None] = mapped_column(String(2000))
    position: Mapped[int]  # among the items with the same parent
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())
    # Set only on the default items, which the installation creates.
    default_key: Mapped[str | None] = mapped_column(String(64))

    @property
    def predefined(self) -> bool:
        return bool(self.default_key)


class MenuItemRole(Base):
    """A role whose holders see a menu item."""

    __tablename__ = "menu_item_roles"
    __table_args__ = (Index("ix_menu_item_roles_role", "role_id"),)

    menu_item_id: Mapped[str] = mapped_column(ForeignKey("menu_items.id"), primary_key=True)
    role_id: Mapped[str] = mapped_column(ForeignKey("roles.id"), primary_key=True)
    customer_id: Mapped[str] = mapped_column(String(64))
    tenant_id: Mapped[str] = mapped_column(String(64))
