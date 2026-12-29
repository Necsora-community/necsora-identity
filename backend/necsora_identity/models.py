from datetime import UTC, date, datetime

from necsora_core import ModuleTables, UsageTables
from necsora_core.events import EventTables
from necsora_core.tables import authorship_columns, primary_key
from sqlalchemy import (
    JSON,
    Date,
    DateTime,
    ForeignKey,
    Index,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    select,
)
from sqlalchemy.engine import Dialect
from sqlalchemy.orm import DeclarativeBase, Mapped, aliased, column_property, mapped_column
from sqlalchemy.types import TypeDecorator

from .domains import domain_field, domain_table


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


# Domain tables: the values a field can take (see domains.py).
EnumUserStatus = domain_table(Base, "user_status")
EnumAgentClientStatus = domain_table(Base, "agent_client_status")
EnumMemberType = domain_table(Base, "member_type")
EnumSubjectType = domain_table(Base, "subject_type")
EnumPermissionKind = domain_table(Base, "permission_kind")


class User(Base):
    """A person in one tenant.

    ``external_subject`` is the ``sub`` the external identity provider gives them. The same
    person can exist in several tenants: email and subject are unique per tenant."""

    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("customer_id", "tenant_id", "email", name="uq_user_email"),
        UniqueConstraint("customer_id", "tenant_id", "external_subject", name="uq_user_subject"),
        Index("ix_users_tenant", "customer_id", "tenant_id", "user_id"),
        UniqueConstraint("user_id", name="uq_users_user_id"),
    )

    id_users = primary_key("users")
    id: Mapped[str] = mapped_column("user_id", String(26))  # public identifier
    customer_id: Mapped[str] = mapped_column(String(64))
    tenant_id: Mapped[str] = mapped_column(String(64))
    email: Mapped[str] = mapped_column(String(320))
    display_name: Mapped[str] = mapped_column(String(200))
    external_subject: Mapped[str | None] = mapped_column(String(200))
    id_enum_user_status: Mapped[int] = mapped_column(
        ForeignKey("enum_user_status.id_enum_user_status")
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())
    deactivated_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    created_by, updated_by = authorship_columns()


class UserAvatar(Base):
    """The profile photo of a person: one per account of a customer, whatever the tenant."""

    __tablename__ = "user_avatars"
    __table_args__ = (UniqueConstraint("customer_id", "subject", name="uq_user_avatars"),)

    id_user_avatars = primary_key("user_avatars")
    customer_id: Mapped[str] = mapped_column(String(64))
    subject: Mapped[str] = mapped_column(String(200))  # the `sub` of the token
    content_type: Mapped[str] = mapped_column(String(20))
    data: Mapped[bytes] = mapped_column(LargeBinary)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime())
    created_by, updated_by = authorship_columns()


class AgentClient(Base):
    """An agent allowed to act in a tenant with the listed scopes, on behalf of a person.

    Credentials are not stored here: tokens come from the external identity provider.
    """

    __tablename__ = "agent_clients"
    __table_args__ = (
        UniqueConstraint("customer_id", "tenant_id", "name", name="uq_agent_client_name"),
        Index("ix_agent_clients_tenant", "customer_id", "tenant_id", "agent_client_id"),
        UniqueConstraint("agent_client_id", name="uq_agent_clients_agent_client_id"),
    )

    id_agent_clients = primary_key("agent_clients")
    id: Mapped[str] = mapped_column("agent_client_id", String(26))  # public identifier
    customer_id: Mapped[str] = mapped_column(String(64))
    tenant_id: Mapped[str] = mapped_column(String(64))
    id_users: Mapped[int] = mapped_column(ForeignKey("users.id_users"), index=True)  # the owner
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(Text)
    scopes: Mapped[list[str]] = mapped_column(JSON, default=list)
    id_enum_agent_client_status: Mapped[int] = mapped_column(
        ForeignKey("enum_agent_client_status.id_enum_agent_client_status")
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    created_by, updated_by = authorship_columns()


class Group(Base):
    """A set of users and agents of a tenant, valid from a day to an optional last day."""

    __tablename__ = "groups"
    __table_args__ = (
        UniqueConstraint("customer_id", "tenant_id", "module", "name_key", name="uq_group_name"),
        Index("ix_groups_tenant", "customer_id", "tenant_id", "group_id"),
        UniqueConstraint("group_id", name="uq_groups_group_id"),
    )

    id_groups = primary_key("groups")
    id: Mapped[str] = mapped_column("group_id", String(26))  # public identifier
    customer_id: Mapped[str] = mapped_column(String(64))
    tenant_id: Mapped[str] = mapped_column(String(64))
    name: Mapped[str] = mapped_column(String(100))
    name_key: Mapped[str] = mapped_column(String(300))  # name, case-folded
    # The module that declared a predefined group; empty for ordinary groups.
    module: Mapped[str] = mapped_column(String(64), default="")
    valid_from: Mapped[date] = mapped_column(Date)
    valid_to: Mapped[date | None] = mapped_column(Date)  # included
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())
    created_by, updated_by = authorship_columns()

    @property
    def predefined(self) -> bool:
        return bool(self.module)


class GroupMember(Base):
    """A user or an agent in a group."""

    __tablename__ = "group_members"
    __table_args__ = (
        Index("ix_group_members_member", "customer_id", "tenant_id", "member_id", "id_groups"),
        UniqueConstraint("id_groups", "member_id", name="uq_group_members"),
    )

    id_group_members = primary_key("group_members")
    id_groups: Mapped[int] = mapped_column(ForeignKey("groups.id_groups"))
    member_id: Mapped[str] = mapped_column(String(26))
    id_enum_member_type: Mapped[int] = mapped_column(
        ForeignKey("enum_member_type.id_enum_member_type")
    )
    customer_id: Mapped[str] = mapped_column(String(64))
    tenant_id: Mapped[str] = mapped_column(String(64))
    added_at: Mapped[datetime] = mapped_column(UTCDateTime())
    created_by, updated_by = authorship_columns()


class Permission(Base):
    """A function or a type of data that a module declared in a tenant."""

    __tablename__ = "permissions"
    __table_args__ = (
        UniqueConstraint(
            "customer_id",
            "tenant_id",
            "module",
            "id_enum_permission_kind",
            "name",
            name="uq_permissions",
        ),
    )

    id_permissions = primary_key("permissions")
    customer_id: Mapped[str] = mapped_column(String(64))
    tenant_id: Mapped[str] = mapped_column(String(64))
    module: Mapped[str] = mapped_column(String(64))
    id_enum_permission_kind: Mapped[int] = mapped_column(
        ForeignKey("enum_permission_kind.id_enum_permission_kind")
    )
    name: Mapped[str] = mapped_column(String(100))
    scope: Mapped[str] = mapped_column(String(100))  # the scope an agent needs
    created_by, updated_by = authorship_columns()


class Role(Base):
    """A set of permissions of a tenant."""

    __tablename__ = "roles"
    __table_args__ = (
        UniqueConstraint("customer_id", "tenant_id", "module", "name_key", name="uq_role_name"),
        Index("ix_roles_tenant", "customer_id", "tenant_id", "role_id"),
        UniqueConstraint("role_id", name="uq_roles_role_id"),
    )

    id_roles = primary_key("roles")
    id: Mapped[str] = mapped_column("role_id", String(26))  # public identifier
    customer_id: Mapped[str] = mapped_column(String(64))
    tenant_id: Mapped[str] = mapped_column(String(64))
    # The module that declared a predefined role; empty for the tenant's own.
    module: Mapped[str] = mapped_column(String(64), default="")
    name: Mapped[str] = mapped_column(String(100))
    name_key: Mapped[str] = mapped_column(String(300))  # name, case-folded
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())
    created_by, updated_by = authorship_columns()


class RolePermission(Base):
    """A permission a role names. It grants nothing while no module declares it."""

    __tablename__ = "role_permissions"
    __table_args__ = (
        UniqueConstraint(
            "id_roles", "module", "id_enum_permission_kind", "name", name="uq_role_permissions"
        ),
    )

    id_role_permissions = primary_key("role_permissions")
    id_roles: Mapped[int] = mapped_column(ForeignKey("roles.id_roles"))
    module: Mapped[str] = mapped_column(String(64))
    id_enum_permission_kind: Mapped[int] = mapped_column(
        ForeignKey("enum_permission_kind.id_enum_permission_kind")
    )
    name: Mapped[str] = mapped_column(String(100))
    customer_id: Mapped[str] = mapped_column(String(64))
    tenant_id: Mapped[str] = mapped_column(String(64))
    created_by, updated_by = authorship_columns()


class RoleAssignment(Base):
    """A role given to a user, an agent or a group."""

    __tablename__ = "role_assignments"
    __table_args__ = (
        Index("ix_role_assignments_subject", "customer_id", "tenant_id", "subject_id"),
        UniqueConstraint("id_roles", "subject_id", name="uq_role_assignments"),
    )

    id_role_assignments = primary_key("role_assignments")
    id_roles: Mapped[int] = mapped_column(ForeignKey("roles.id_roles"))
    subject_id: Mapped[str] = mapped_column(String(26))
    id_enum_subject_type: Mapped[int] = mapped_column(
        ForeignKey("enum_subject_type.id_enum_subject_type")
    )
    customer_id: Mapped[str] = mapped_column(String(64))
    tenant_id: Mapped[str] = mapped_column(String(64))
    assigned_at: Mapped[datetime] = mapped_column(UTCDateTime())
    created_by, updated_by = authorship_columns()


class Profile(Base):
    """A set of roles, valid from a day to an optional last day."""

    __tablename__ = "profiles"
    __table_args__ = (
        UniqueConstraint("customer_id", "tenant_id", "name_key", name="uq_profile_name"),
        Index("ix_profiles_tenant", "customer_id", "tenant_id", "profile_id"),
        UniqueConstraint("profile_id", name="uq_profiles_profile_id"),
    )

    id_profiles = primary_key("profiles")
    id: Mapped[str] = mapped_column("profile_id", String(26))  # public identifier
    customer_id: Mapped[str] = mapped_column(String(64))
    tenant_id: Mapped[str] = mapped_column(String(64))
    name: Mapped[str] = mapped_column(String(100))
    name_key: Mapped[str] = mapped_column(String(300))  # name, case-folded
    valid_from: Mapped[date] = mapped_column(Date)
    valid_to: Mapped[date | None] = mapped_column(Date)  # included
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())
    created_by, updated_by = authorship_columns()


class ProfileRole(Base):
    __tablename__ = "profile_roles"
    __table_args__ = (
        Index("ix_profile_roles_role", "id_roles"),
        UniqueConstraint("id_profiles", "id_roles", name="uq_profile_roles"),
    )

    id_profile_roles = primary_key("profile_roles")
    id_profiles: Mapped[int] = mapped_column(ForeignKey("profiles.id_profiles"))
    id_roles: Mapped[int] = mapped_column(ForeignKey("roles.id_roles"))
    customer_id: Mapped[str] = mapped_column(String(64))
    tenant_id: Mapped[str] = mapped_column(String(64))
    created_by, updated_by = authorship_columns()


class ProfileAssignment(Base):
    """A profile given to a user, an agent or a group."""

    __tablename__ = "profile_assignments"
    __table_args__ = (
        Index("ix_profile_assignments_subject", "customer_id", "tenant_id", "subject_id"),
        UniqueConstraint("id_profiles", "subject_id", name="uq_profile_assignments"),
    )

    id_profile_assignments = primary_key("profile_assignments")
    id_profiles: Mapped[int] = mapped_column(ForeignKey("profiles.id_profiles"))
    subject_id: Mapped[str] = mapped_column(String(26))
    id_enum_subject_type: Mapped[int] = mapped_column(
        ForeignKey("enum_subject_type.id_enum_subject_type")
    )
    customer_id: Mapped[str] = mapped_column(String(64))
    tenant_id: Mapped[str] = mapped_column(String(64))
    assigned_at: Mapped[datetime] = mapped_column(UTCDateTime())
    created_by, updated_by = authorship_columns()


class GroupInheritance(Base):
    """``group_id`` inherits from ``inherited_group_id``: members of the first are members of
    the second."""

    __tablename__ = "group_inheritances"
    __table_args__ = (
        Index("ix_group_inheritances_inherited", "customer_id", "tenant_id", "id_groups_inherited"),
        UniqueConstraint(
            "customer_id",
            "tenant_id",
            "id_groups",
            "id_groups_inherited",
            name="uq_group_inheritances",
        ),
    )

    id_group_inheritances = primary_key("group_inheritances")
    customer_id: Mapped[str] = mapped_column(String(64))
    tenant_id: Mapped[str] = mapped_column(String(64))
    id_groups: Mapped[int] = mapped_column(ForeignKey("groups.id_groups"))
    # the second reference to groups: the inherited one
    id_groups_inherited: Mapped[int] = mapped_column(ForeignKey("groups.id_groups"))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())
    created_by, updated_by = authorship_columns()


class MenuItem(Base):
    """A node of a tenant's menu."""

    __tablename__ = "menu_items"
    __table_args__ = (
        Index("ix_menu_items_parent", "customer_id", "tenant_id", "id_menu_items_parent"),
        Index("uq_menu_items_default", "customer_id", "tenant_id", "default_key", unique=True),
        UniqueConstraint("menu_item_id", name="uq_menu_items_menu_item_id"),
    )

    id_menu_items = primary_key("menu_items")
    id: Mapped[str] = mapped_column("menu_item_id", String(26))  # public identifier
    customer_id: Mapped[str] = mapped_column(String(64))
    tenant_id: Mapped[str] = mapped_column(String(64))
    id_menu_items_parent: Mapped[int | None] = mapped_column(
        ForeignKey("menu_items.id_menu_items")
    )  # None: top level
    description: Mapped[str] = mapped_column(String(200))
    notes: Mapped[str | None] = mapped_column(String(2000))
    url: Mapped[str | None] = mapped_column(String(2000))
    position: Mapped[int]  # among the items with the same parent
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())
    # Set only on the default items, which the installation creates.
    default_key: Mapped[str | None] = mapped_column(String(64))
    created_by, updated_by = authorship_columns()

    @property
    def predefined(self) -> bool:
        return bool(self.default_key)


class MenuItemRole(Base):
    """A role whose holders see a menu item."""

    __tablename__ = "menu_item_roles"
    __table_args__ = (
        Index("ix_menu_item_roles_role", "id_roles"),
        UniqueConstraint("id_menu_items", "id_roles", name="uq_menu_item_roles"),
    )

    id_menu_item_roles = primary_key("menu_item_roles")
    id_menu_items: Mapped[int] = mapped_column(ForeignKey("menu_items.id_menu_items"))
    id_roles: Mapped[int] = mapped_column(ForeignKey("roles.id_roles"))
    customer_id: Mapped[str] = mapped_column(String(64))
    tenant_id: Mapped[str] = mapped_column(String(64))
    created_by, updated_by = authorship_columns()


# ---- Public identifiers of the referenced rows ---------------------------------------------
# Tables reference each other by primary key; the API and the events speak of the public
# identifiers. These read-only attributes give them, also inside queries.


def _public_id(parent, foreign_key):
    return column_property(
        select(parent.id)
        .where(getattr(parent, f"id_{parent.__table__.name}") == foreign_key)
        .correlate_except(parent)
        .scalar_subquery()
    )


AgentClient.owner_user_id = _public_id(User, AgentClient.id_users)
GroupMember.group_id = _public_id(Group, GroupMember.id_groups)
RolePermission.role_id = _public_id(Role, RolePermission.id_roles)
RoleAssignment.role_id = _public_id(Role, RoleAssignment.id_roles)
ProfileRole.profile_id = _public_id(Profile, ProfileRole.id_profiles)
ProfileRole.role_id = _public_id(Role, ProfileRole.id_roles)
ProfileAssignment.profile_id = _public_id(Profile, ProfileAssignment.id_profiles)
GroupInheritance.group_id = _public_id(Group, GroupInheritance.id_groups)
MenuItemRole.menu_item_id = _public_id(MenuItem, MenuItemRole.id_menu_items)
MenuItemRole.role_id = _public_id(Role, MenuItemRole.id_roles)

_inherited, _parent = aliased(Group), aliased(MenuItem)
GroupInheritance.inherited_group_id = column_property(
    select(_inherited.id)
    .where(_inherited.id_groups == GroupInheritance.id_groups_inherited)
    .correlate_except(_inherited)
    .scalar_subquery()
)
MenuItem.parent_id = column_property(
    select(_parent.id)
    .where(_parent.id_menu_items == MenuItem.id_menu_items_parent)
    .correlate_except(_parent)
    .scalar_subquery()
)


def key_of(model, public_id: str):
    """The primary key of the row with that public identifier, to be written in a foreign key.
    Empty, so refused by the database, when the row is gone."""
    key = getattr(model, f"id_{model.__table__.name}")
    return select(key).where(model.id == public_id).scalar_subquery()


# The fields that take their values from a domain table.
domain_field(User, "status", EnumUserStatus, default="active")
domain_field(AgentClient, "status", EnumAgentClientStatus, default="active")
domain_field(GroupMember, "member_type", EnumMemberType)
domain_field(Permission, "kind", EnumPermissionKind)
domain_field(RolePermission, "kind", EnumPermissionKind)
domain_field(RoleAssignment, "subject_type", EnumSubjectType)
domain_field(ProfileAssignment, "subject_type", EnumSubjectType)
