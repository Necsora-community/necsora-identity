"""Roles and permissions, without HTTP.

A module declares in a tenant the functions it runs and the data it shows; roles collect those
permissions and are assigned to users, agents and groups. Nothing is cached: every answer is
computed from what is stored, so a change applies from the next check.

Every function works inside the caller's transaction: nothing is committed here.
"""

from dataclasses import dataclass
from typing import NamedTuple

from necsora_core import Conflict, NotFound, Problem, Tenant, new_ulid
from necsora_core.events import EventBus
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from . import COMPONENT, groups, inheritance, menus, profiles
from .api.common import in_tenant, now
from .models import AgentClient, Permission, Role, RoleAssignment, RolePermission
from .modules import free_name

ROLE_CREATED = f"com.necsora.{COMPONENT}.role.created"
ROLE_UPDATED = f"com.necsora.{COMPONENT}.role.updated"
ROLE_DELETED = f"com.necsora.{COMPONENT}.role.deleted"
ROLE_ASSIGNED = f"com.necsora.{COMPONENT}.role.assigned"
ROLE_UNASSIGNED = f"com.necsora.{COMPONENT}.role.unassigned"


class Ref(NamedTuple):
    """A permission: run a function or see a type of data of a module."""

    module: str
    kind: str
    name: str


@dataclass(frozen=True, order=True)
class Source:
    """Why a subject has a permission: a role, or being in a module's admin group."""

    role_id: str | None
    via: str  # "direct", "group" or "admin-group"
    group_id: str | None = None
    profile_id: str | None = None


# ---- Roles --------------------------------------------------------------------------------


def publish(
    session: Session, bus: EventBus, tenant: Tenant, type_: str, role_id: str, data: dict
) -> None:
    bus.publish(
        session,
        type_,
        {"roleId": role_id, **data},
        subject=role_id,
        customer_id=tenant.customer_id,
        tenant_id=tenant.id,
    )


def get_role(session: Session, tenant: Tenant, role_id: str, *, lock: bool = False) -> Role:
    query = select(Role).where(Role.id == role_id)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    role = session.scalar(query)
    if role is None or (role.customer_id, role.tenant_id) != tenant.key:
        raise NotFound(f"Role {role_id} does not exist")
    return role


def check_not_predefined(role: Role) -> None:
    if role.module:
        raise Conflict(
            f"Role {role.id} is predefined by the module '{role.module}': "
            "it cannot be changed or deleted"
        )


def permissions_of_roles(session: Session, role_ids: list[str]) -> dict[str, list[Ref]]:
    out: dict[str, list[Ref]] = {role_id: [] for role_id in role_ids}
    query = select(RolePermission).where(RolePermission.role_id.in_(role_ids))
    for row in session.scalars(query):
        out[row.role_id].append(Ref(row.module, row.kind, row.name))
    return {role_id: sorted(refs) for role_id, refs in out.items()}


def role_data(session: Session, role: Role) -> dict:
    refs = permissions_of_roles(session, [role.id])[role.id]
    return {
        "name": role.name,
        "module": role.module or None,
        "permissions": [ref._asdict() for ref in refs],
    }


def declared(session: Session, tenant: Tenant, module: str | None = None) -> dict[Ref, str]:
    """The declared permissions, each with the scope an agent needs for it."""
    query = select(Permission).where(in_tenant(Permission, tenant))
    if module:
        query = query.where(Permission.module == module)
    return {Ref(p.module, p.kind, p.name): p.scope for p in session.scalars(query)}


def set_permissions(session: Session, tenant: Tenant, role: Role, refs: set[Ref]) -> None:
    session.execute(delete(RolePermission).where(RolePermission.id_roles == role.id_roles))
    for ref in sorted(refs):
        session.add(
            RolePermission(
                id_roles=role.id_roles,
                customer_id=tenant.customer_id,
                tenant_id=tenant.id,
                **ref._asdict(),
            )
        )
    session.flush()


def check_declared(session: Session, tenant: Tenant, refs: set[Ref]) -> None:
    if missing := sorted(refs - declared(session, tenant).keys()):
        names = ", ".join(f"{r.module}/{r.kind}/{r.name}" for r in missing)
        detail = f"Not declared by any module of the tenant: {names}"
        raise Problem(422, "undeclared-permission", "Undeclared permission", detail)


def new_role(session: Session, tenant: Tenant, name: str, module: str = "") -> Role:
    role = Role(
        id=new_ulid(),
        customer_id=tenant.customer_id,
        tenant_id=tenant.id,
        module=module,
        name=name,
        name_key=name.casefold(),
        created_at=now(),
    )
    session.add(role)
    session.flush()
    return role


def delete_role(session: Session, bus: EventBus, tenant: Tenant, role: Role) -> None:
    """Delete a role and its assignments, and take it out of every profile and menu item. The
    assignments are not published one by one: the event lists the users who held the role."""
    profiles.remove_role_everywhere(session, bus, tenant, role.id)
    menus.remove_role_everywhere(session, bus, tenant, role.id)
    holders = select(RoleAssignment).where(RoleAssignment.id_roles == role.id_roles)
    user_ids = sorted(a.subject_id for a in session.scalars(holders) if a.subject_type == "user")
    session.execute(delete(RoleAssignment).where(RoleAssignment.id_roles == role.id_roles))
    session.execute(delete(RolePermission).where(RolePermission.id_roles == role.id_roles))
    if session.execute(delete(Role).where(Role.id == role.id)).rowcount:
        publish(session, bus, tenant, ROLE_DELETED, role.id, {"userIds": user_ids})


# ---- Module setup -------------------------------------------------------------------------


def set_up_module(
    session: Session,
    bus: EventBus,
    tenant: Tenant,
    module: str,
    permissions: dict[tuple[str, str], str],
    roles: dict[str, set[tuple[str, str]]],
) -> list[Role]:
    """Make the module's declarations and predefined roles in the tenant exactly those given.

    ``permissions`` maps (kind, name) to the agent scope; ``roles`` maps a role name to the
    (kind, name) pairs it grants, all of the module itself. Returns the predefined roles."""
    session.execute(
        delete(Permission).where(in_tenant(Permission, tenant), Permission.module == module)
    )
    for (kind, name), scope in permissions.items():
        session.add(
            Permission(
                customer_id=tenant.customer_id,
                tenant_id=tenant.id,
                module=module,
                kind=kind,
                name=name,
                scope=scope,
            )
        )
    session.flush()
    present = {role.name_key: role for role in module_roles(session, tenant, module)}
    wanted = {name.casefold(): (name, granted) for name, granted in roles.items()}
    for key, role in present.items():
        if key not in wanted:
            _withdraw(session, bus, tenant, role)
    for key, (name, granted) in wanted.items():
        refs = {Ref(module, kind, permission) for kind, permission in granted}
        role = present.get(key)
        if role is None:
            role = new_role(session, tenant, name, module)
            set_permissions(session, tenant, role, refs)
            type_ = ROLE_CREATED
        elif role.name != name or set(permissions_of_roles(session, [role.id])[role.id]) != refs:
            role.name = name
            set_permissions(session, tenant, role, refs)
            type_ = ROLE_UPDATED
        else:
            continue
        publish(session, bus, tenant, type_, role.id, role_data(session, role))
    return module_roles(session, tenant, module)


def remove_module(session: Session, bus: EventBus, tenant: Tenant, module: str) -> None:
    set_up_module(session, bus, tenant, module, {}, {})


def module_roles(session: Session, tenant: Tenant, module: str) -> list[Role]:
    query = select(Role).where(in_tenant(Role, tenant), Role.module == module)
    return list(session.scalars(query.order_by(Role.id)))


def _withdraw(session: Session, bus: EventBus, tenant: Tenant, role: Role) -> None:
    """Make a predefined role ordinary: it keeps its assignments and permissions."""
    name = free_name(session, tenant, Role, role.name, role.module)
    role.module, role.name, role.name_key = "", name, name.casefold()
    session.flush()
    publish(session, bus, tenant, ROLE_UPDATED, role.id, role_data(session, role))


# ---- Assignments --------------------------------------------------------------------------


def find_assignment(session: Session, role: Role, subject_id: str) -> RoleAssignment | None:
    query = select(RoleAssignment).where(
        RoleAssignment.id_roles == role.id_roles, RoleAssignment.subject_id == subject_id
    )
    return session.scalar(query)


def assign(
    session: Session, bus: EventBus, tenant: Tenant, role: Role, subject_id: str
) -> RoleAssignment:
    subject_type, subject = groups.find_subject(session, tenant, subject_id, lock=True)
    if subject_type != "group" and subject.status != "active":
        raise Conflict("Only an active user or agent can be given a role")
    if existing := find_assignment(session, role, subject_id):
        return existing
    assignment = RoleAssignment(
        id_roles=role.id_roles,
        subject_id=subject_id,
        subject_type=subject_type,
        customer_id=tenant.customer_id,
        tenant_id=tenant.id,
        assigned_at=now(),
    )
    session.add(assignment)
    session.flush()
    _publish_assignment(session, bus, tenant, ROLE_ASSIGNED, assignment)
    return assignment


def unassign(session: Session, bus: EventBus, tenant: Tenant, role: Role, subject_id: str) -> None:
    groups.find_subject(session, tenant, subject_id)
    assignment = find_assignment(session, role, subject_id)
    if assignment is None:
        return
    removed = session.execute(
        delete(RoleAssignment).where(
            RoleAssignment.id_roles == role.id_roles, RoleAssignment.subject_id == subject_id
        )
    ).rowcount
    if removed:
        _publish_assignment(session, bus, tenant, ROLE_UNASSIGNED, assignment)


def unassign_all(session: Session, bus: EventBus, tenant: Tenant, subject_id: str) -> None:
    """For a deactivated user, a revoked agent or a deleted group: roles and profiles."""
    profiles.unassign_all(session, bus, tenant, subject_id)
    query = select(RoleAssignment).where(
        in_tenant(RoleAssignment, tenant), RoleAssignment.subject_id == subject_id
    )
    for assignment in list(session.scalars(query.order_by(RoleAssignment.role_id))):
        session.delete(assignment)
        _publish_assignment(session, bus, tenant, ROLE_UNASSIGNED, assignment)


def _publish_assignment(
    session: Session, bus: EventBus, tenant: Tenant, type_: str, assignment: RoleAssignment
) -> None:
    data = {"subjectId": assignment.subject_id, "subjectType": assignment.subject_type}
    publish(session, bus, tenant, type_, assignment.role_id, data)


# ---- Resolution ---------------------------------------------------------------------------


def _checked_subject(session: Session, tenant: Tenant, subject_id: str):
    """A check is about someone who acts: a user or an agent."""
    try:
        return groups.find_member(session, tenant, subject_id)[1]
    except NotFound:
        raise NotFound(f"User or agent {subject_id} does not exist") from None


def _source_order(source: Source) -> tuple[str, str, str, str]:
    return (source.via, source.role_id or "", source.group_id or "", source.profile_id or "")


def role_sources(
    session: Session, tenant: Tenant, subject_id: str, group_ids: list[str]
) -> list[Source]:
    """The roles of a user or agent: given to it or to one of ``group_ids``, alone or in a
    profile valid today."""
    holders = [subject_id, *group_ids]
    query = select(RoleAssignment).where(
        in_tenant(RoleAssignment, tenant), RoleAssignment.subject_id.in_(holders)
    )
    given = [(a.subject_id, None, a.role_id) for a in session.scalars(query)]
    given += profiles.valid_roles(session, tenant, holders, now().date())
    return [
        Source(role_id, "direct", None, profile_id)
        if holder == subject_id
        else Source(role_id, "group", holder, profile_id)
        for holder, profile_id, role_id in given
    ]


def held_roles(session: Session, tenant: Tenant, subject_id: str) -> set[str]:
    """The roles a user or agent holds today; none if deactivated or revoked."""
    if _checked_subject(session, tenant, subject_id).status != "active":
        return set()
    counted = inheritance.valid_groups_of(session, tenant, subject_id, now().date())
    group_ids = [group.id for group in session.scalars(counted)]
    return {s.role_id for s in role_sources(session, tenant, subject_id, group_ids)}


def effective(session: Session, tenant: Tenant, subject_id: str) -> dict[Ref, list[Source]]:
    """The permissions of a user or agent, each with where it comes from.

    A deactivated user or revoked agent has none. An agent has only those whose scope it
    holds."""
    subject = _checked_subject(session, tenant, subject_id)
    if subject.status != "active":
        return {}
    counted = inheritance.valid_groups_of(session, tenant, subject_id, now().date())
    valid = list(session.scalars(counted))
    sources = role_sources(session, tenant, subject_id, [g.id for g in valid])
    granted = permissions_of_roles(session, sorted({s.role_id for s in sources}))
    scopes = declared(session, tenant)
    held = [(ref, source) for source in sources for ref in granted[source.role_id]]
    # The admin group of a module holds all its permissions, those declared later included.
    admin_of = {g.module: g.id for g in valid if g.module and g.name_key == "admin"}
    held += [
        (ref, Source(None, "admin-group", admin_of[ref.module]))
        for ref in scopes
        if ref.module in admin_of
    ]
    out: dict[Ref, set[Source]] = {}
    for ref, source in held:
        if ref not in scopes:
            continue
        if isinstance(subject, AgentClient) and scopes[ref] not in subject.scopes:
            continue
        out.setdefault(ref, set()).add(source)
    return {ref: sorted(found, key=_source_order) for ref, found in sorted(out.items())}
