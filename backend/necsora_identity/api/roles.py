"""Roles, what modules declare, assignments and permission checks, per application tenant."""

import logging
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Query, Response
from necsora_core import Conflict, Problem, TenantDep
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from .. import permissions
from ..models import Role, RoleAssignment
from .access import ManageAccess, ReadAccess
from .common import (
    BusDep,
    CamelModel,
    Cursor,
    Id,
    Limit,
    SessionDep,
    in_tenant,
    paginate,
)
from .groups import Name
from .identity import Scope
from .modules import CanSetUp, ModuleName, check_case, check_other_module, run_setup

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/tenants/{tenantId}")

Kind = Literal["function", "data"]
PermissionName = Annotated[str, Field(max_length=100, pattern="^[a-z][a-z0-9-]*$")]
ModuleField = Annotated[str, Field(max_length=64, pattern="^[a-z][a-z0-9]*(-[a-z0-9]+)*$")]
# Cursors made of several parts: "module/kind/name".
KeyCursor = Annotated[str | None, Query(max_length=200)]


class PermissionRef(CamelModel):
    module: ModuleField
    kind: Kind
    name: PermissionName


class RoleCreate(CamelModel):
    name: Name
    permissions: list[PermissionRef] = Field(default_factory=list, max_length=500)


class RoleUpdate(CamelModel):
    # Without "| None": these may be left out, but not set to null.
    name: Name = None
    permissions: list[PermissionRef] = Field(default=None, max_length=500)


class RoleOut(CamelModel):
    id: str
    name: str
    module: str | None
    predefined: bool
    permissions: list[PermissionRef]


class RolePage(CamelModel):
    items: list[RoleOut]
    next_cursor: str | None = None


class AssignmentOut(CamelModel):
    role_id: str
    subject_id: str
    subject_type: Literal["user", "agent", "group"]
    assigned_at: datetime


class AssignmentPage(CamelModel):
    items: list[AssignmentOut]
    next_cursor: str | None = None


class DeclaredPermission(PermissionRef):
    scope: str


class DeclaredPermissionPage(CamelModel):
    items: list[DeclaredPermission]
    next_cursor: str | None = None


class PermissionCheck(CamelModel):
    allowed: bool


class SourceOut(CamelModel):
    role_id: str | None = None
    via: Literal["direct", "group", "admin-group"]
    group_id: str | None = None
    profile_id: str | None = None


class SubjectPermission(PermissionRef):
    sources: list[SourceOut]


class SubjectPermissionPage(CamelModel):
    items: list[SubjectPermission]
    next_cursor: str | None = None


class Declaration(CamelModel):
    name: PermissionName
    scope: Scope = Field(description="The scope an agent needs for this permission")


class OwnPermission(CamelModel):
    kind: Kind
    name: PermissionName


class PredefinedRole(CamelModel):
    name: Name
    permissions: list[OwnPermission] = Field(max_length=500)


class ModulePermissionsSetup(CamelModel):
    functions: list[Declaration] = Field(max_length=500)
    data: list[Declaration] = Field(max_length=500)
    roles: list[PredefinedRole] = Field(max_length=100)


class ModulePermissions(CamelModel):
    permissions: list[DeclaredPermission]
    roles: list[RoleOut]


def _roles_out(session, rows: list[Role]) -> list[RoleOut]:
    granted = permissions.permissions_of_roles(session, [r.id for r in rows])
    return [
        RoleOut(
            id=r.id,
            name=r.name,
            module=r.module or None,
            predefined=bool(r.module),
            permissions=[PermissionRef(**ref._asdict()) for ref in granted[r.id]],
        )
        for r in rows
    ]


def _refs(items: list[PermissionRef]) -> set[permissions.Ref]:
    return {permissions.Ref(i.module, i.kind, i.name) for i in items}


def _declared_out(found: dict[permissions.Ref, str]) -> list[DeclaredPermission]:
    ordered = sorted(found.items())
    return [DeclaredPermission(**ref._asdict(), scope=scope) for ref, scope in ordered]


def _page_by_key(items: list, limit: int, cursor: str | None) -> tuple[list, str | None]:
    """A page of permissions, ordered by module, kind and name."""

    def key(item) -> str:
        return f"{item.module}/{item.kind}/{item.name}"

    items = sorted(items, key=key)
    if cursor:
        items = [i for i in items if key(i) > cursor]
    page = items[:limit]
    return page, key(page[-1]) if len(items) > limit else None


# ---- Roles --------------------------------------------------------------------------------


@router.post(
    "/roles",
    status_code=201,
    response_model=RoleOut,
    operation_id="createRole",
    summary="Create a role",
    tags=["roles"],
)
def create_role(
    body: RoleCreate, principal: ManageAccess, tenant: TenantDep, session: SessionDep, bus: BusDep
) -> RoleOut:
    """Requires scope `necsora-identity:admin`, or being in identity's `admin` group. Names are
    unique among the tenant's own roles, ignoring case. Only declared permissions can be named."""
    refs = _refs(body.permissions)
    permissions.check_declared(session, tenant, refs)
    try:
        role = permissions.new_role(session, tenant, body.name)
    except IntegrityError as exc:
        session.rollback()
        raise Conflict(f"The tenant already has a role named '{body.name}'") from exc
    permissions.set_permissions(session, tenant, role, refs)
    permissions.publish(
        session,
        bus,
        tenant,
        permissions.ROLE_CREATED,
        role.id,
        permissions.role_data(session, role),
    )
    session.commit()
    logger.info("Role created", extra={"roleId": role.id})
    return _roles_out(session, [role])[0]


@router.get(
    "/roles",
    response_model=RolePage,
    operation_id="listRoles",
    summary="List the roles of a tenant",
    tags=["roles"],
)
def list_roles(
    principal: ReadAccess,
    tenant: TenantDep,
    session: SessionDep,
    name: Annotated[str | None, Query(max_length=100)] = None,
    module: Annotated[str | None, Query(max_length=64)] = None,
    limit: Limit = 50,
    cursor: Cursor = None,
) -> RolePage:
    """Requires scope `necsora-identity:read`, or being in identity's `admin` group. Filters combine
    with AND."""
    query = select(Role).where(in_tenant(Role, tenant))
    if name:
        query = query.where(Role.name_key == name.casefold())
    if module:
        query = query.where(Role.module == module)
    rows, next_cursor = paginate(session, query, limit, cursor, Role.id)
    return RolePage(items=_roles_out(session, rows), next_cursor=next_cursor)


@router.get(
    "/roles/{role_id}",
    response_model=RoleOut,
    operation_id="getRole",
    summary="Get a role",
    tags=["roles"],
)
def get_role(role_id: Id, principal: ReadAccess, tenant: TenantDep, session: SessionDep) -> RoleOut:
    """Requires scope `necsora-identity:read`, or being in identity's `admin` group."""
    return _roles_out(session, [permissions.get_role(session, tenant, role_id)])[0]


@router.patch(
    "/roles/{role_id}",
    response_model=RoleOut,
    operation_id="updateRole",
    summary="Rename a role or change its permissions",
    tags=["roles"],
)
def update_role(
    role_id: Id,
    body: RoleUpdate,
    principal: ManageAccess,
    tenant: TenantDep,
    session: SessionDep,
    bus: BusDep,
) -> RoleOut:
    """Requires scope `necsora-identity:admin`, or being in identity's `admin` group. Only the
    fields sent change; `permissions` replaces the whole list."""
    role = permissions.get_role(session, tenant, role_id, lock=True)
    permissions.check_not_predefined(role)
    before = permissions.role_data(session, role)
    if body.permissions is not None:
        refs = _refs(body.permissions)
        # What the role already names may stay, even if its module has withdrawn it.
        held = set(permissions.permissions_of_roles(session, [role.id])[role.id])
        permissions.check_declared(session, tenant, refs - held)
        permissions.set_permissions(session, tenant, role, refs)
    if body.name is not None:
        role.name, role.name_key = body.name, body.name.casefold()
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        raise Conflict(f"The tenant already has a role named '{body.name}'") from exc
    after = permissions.role_data(session, role)
    if after != before:
        permissions.publish(session, bus, tenant, permissions.ROLE_UPDATED, role.id, after)
    session.commit()
    return _roles_out(session, [role])[0]


@router.delete(
    "/roles/{role_id}",
    status_code=204,
    operation_id="deleteRole",
    summary="Delete a role",
    tags=["roles"],
)
def delete_role(
    role_id: Id, principal: ManageAccess, tenant: TenantDep, session: SessionDep, bus: BusDep
) -> Response:
    """Requires scope `necsora-identity:admin`, or being in identity's `admin` group. Its
    assignments are dropped with it."""
    role = permissions.get_role(session, tenant, role_id, lock=True)
    permissions.check_not_predefined(role)
    permissions.delete_role(session, bus, tenant, role)
    session.commit()
    logger.info("Role deleted", extra={"roleId": role_id})
    return Response(status_code=204)


# ---- Assignments --------------------------------------------------------------------------


@router.put(
    "/roles/{role_id}/assignments/{subject_id}",
    response_model=AssignmentOut,
    operation_id="assignRole",
    summary="Give a role to a user, an agent or a group",
    tags=["roles"],
)
def assign_role(
    role_id: Id,
    subject_id: Id,
    principal: ManageAccess,
    tenant: TenantDep,
    session: SessionDep,
    bus: BusDep,
) -> RoleAssignment:
    """Requires scope `necsora-identity:admin`, or being in identity's `admin` group. Safe to
    repeat."""
    role = permissions.get_role(session, tenant, role_id)
    try:
        assignment = permissions.assign(session, bus, tenant, role, subject_id)
        session.commit()
    except IntegrityError:
        # Someone else made the same assignment, or deleted the role, in the meantime.
        session.rollback()
        permissions.get_role(session, tenant, role_id)
        role = permissions.get_role(session, tenant, role_id)
        assignment = permissions.find_assignment(session, role, subject_id)
        if assignment is None:
            raise
    return assignment


@router.delete(
    "/roles/{role_id}/assignments/{subject_id}",
    status_code=204,
    operation_id="unassignRole",
    summary="Take a role away from a user, an agent or a group",
    tags=["roles"],
)
def unassign_role(
    role_id: Id,
    subject_id: Id,
    principal: ManageAccess,
    tenant: TenantDep,
    session: SessionDep,
    bus: BusDep,
) -> Response:
    """Requires scope `necsora-identity:admin`, or being in identity's `admin` group. Safe to
    repeat."""
    role = permissions.get_role(session, tenant, role_id)
    permissions.unassign(session, bus, tenant, role, subject_id)
    session.commit()
    return Response(status_code=204)


@router.get(
    "/roles/{role_id}/assignments",
    response_model=AssignmentPage,
    operation_id="listRoleAssignments",
    summary="List who has a role",
    tags=["roles"],
)
def list_role_assignments(
    role_id: Id,
    principal: ReadAccess,
    tenant: TenantDep,
    session: SessionDep,
    limit: Limit = 50,
    cursor: Cursor = None,
) -> AssignmentPage:
    """Requires scope `necsora-identity:read`, or being in identity's `admin` group."""
    role = permissions.get_role(session, tenant, role_id)
    query = select(RoleAssignment).where(RoleAssignment.id_roles == role.id_roles)
    rows, next_cursor = paginate(session, query, limit, cursor, RoleAssignment.subject_id)
    return AssignmentPage(
        items=[AssignmentOut.model_validate(r) for r in rows], next_cursor=next_cursor
    )


# ---- Permissions --------------------------------------------------------------------------


@router.get(
    "/permissions",
    response_model=DeclaredPermissionPage,
    operation_id="listDeclaredPermissions",
    summary="List the permissions the modules declare",
    tags=["roles"],
)
def list_declared_permissions(
    principal: ReadAccess,
    tenant: TenantDep,
    session: SessionDep,
    module: Annotated[str | None, Query(max_length=64)] = None,
    limit: Limit = 50,
    cursor: KeyCursor = None,
) -> DeclaredPermissionPage:
    """Requires scope `necsora-identity:read`, or being in identity's `admin` group."""
    found = _declared_out(permissions.declared(session, tenant, module))
    items, next_cursor = _page_by_key(found, limit, cursor)
    return DeclaredPermissionPage(items=items, next_cursor=next_cursor)


@router.get(
    "/subjects/{subject_id}/permission-check",
    response_model=PermissionCheck,
    operation_id="checkPermission",
    summary="Check whether a user or an agent has a permission",
    tags=["roles"],
)
def check_permission(
    subject_id: Id,
    principal: ReadAccess,
    tenant: TenantDep,
    session: SessionDep,
    module: Annotated[str, Query(max_length=64)],
    kind: Kind,
    name: Annotated[str, Query(max_length=100)],
) -> PermissionCheck:
    """Requires scope `necsora-identity:read`, or being in identity's `admin` group. An undeclared
    permission is not allowed."""
    ref = permissions.Ref(module, kind, name)
    return PermissionCheck(allowed=ref in permissions.effective(session, tenant, subject_id))


@router.get(
    "/subjects/{subject_id}/permissions",
    response_model=SubjectPermissionPage,
    operation_id="listSubjectPermissions",
    summary="List the permissions of a user or an agent, and where they come from",
    tags=["roles"],
)
def list_subject_permissions(
    subject_id: Id,
    principal: ReadAccess,
    tenant: TenantDep,
    session: SessionDep,
    limit: Limit = 50,
    cursor: KeyCursor = None,
) -> SubjectPermissionPage:
    """Requires scope `necsora-identity:read`, or being in identity's `admin` group."""
    found = [
        SubjectPermission(**ref._asdict(), sources=[SourceOut.model_validate(s) for s in sources])
        for ref, sources in permissions.effective(session, tenant, subject_id).items()
    ]
    items, next_cursor = _page_by_key(found, limit, cursor)
    return SubjectPermissionPage(items=items, next_cursor=next_cursor)


# ---- Module setup -------------------------------------------------------------------------


def _declarations(body: ModulePermissionsSetup):
    """The body as the maps ``permissions.set_up_module`` takes, after checking it."""

    def invalid(detail: str) -> Problem:
        return Problem(422, "invalid-declaration", "Invalid declaration", detail)

    declared: dict[tuple[str, str], str] = {}
    for kind, items in (("function", body.functions), ("data", body.data)):
        for item in items:
            if (kind, item.name) in declared:
                raise invalid(f"{kind} '{item.name}' is declared twice")
            declared[kind, item.name] = item.scope
    names = [r.name for r in body.roles]
    check_case(names, "role names")
    if len(names) != len(set(names)):
        raise invalid("A role is declared twice")
    roles = {}
    for role in body.roles:
        granted = {(p.kind, p.name) for p in role.permissions}
        if not granted <= declared.keys():
            raise invalid(f"Role '{role.name}' names a permission the module does not declare")
        roles[role.name] = granted
    return declared, roles


@router.put(
    "/modules/{module}/permissions",
    response_model=ModulePermissions,
    operation_id="setUpModulePermissions",
    summary="Set the permissions and predefined roles of a module",
    tags=["modules"],
)
def set_up_module_permissions(
    module: ModuleName,
    body: ModulePermissionsSetup,
    principal: CanSetUp,
    tenant: TenantDep,
    session: SessionDep,
    bus: BusDep,
) -> ModulePermissions:
    """Requires scope `necsora-identity:setup`. Send the full lists: what is left out is no longer
    declared, and a role left out becomes ordinary. Safe to repeat."""
    check_other_module(module)
    declared, roles = _declarations(body)
    rows = run_setup(
        session,
        tenant,
        lambda: permissions.set_up_module(session, bus, tenant, module, declared, roles),
    )
    return ModulePermissions(
        permissions=_declared_out(permissions.declared(session, tenant, module)),
        roles=_roles_out(session, rows),
    )


@router.delete(
    "/modules/{module}/permissions",
    status_code=204,
    operation_id="removeModulePermissions",
    summary="Withdraw the permissions and predefined roles of a module",
    tags=["modules"],
)
def remove_module_permissions(
    module: ModuleName,
    principal: CanSetUp,
    tenant: TenantDep,
    session: SessionDep,
    bus: BusDep,
) -> Response:
    """Requires scope `necsora-identity:setup`. Predefined roles become ordinary and keep their
    assignments. Safe to repeat."""
    check_other_module(module)
    run_setup(session, tenant, lambda: permissions.remove_module(session, bus, tenant, module))
    return Response(status_code=204)
