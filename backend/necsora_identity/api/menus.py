"""The menu of an application tenant, and what each user or agent sees of it."""

import logging
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import APIRouter, Response
from necsora_core import TenantDep
from pydantic import AfterValidator, Field, StringConstraints

from .. import menus, permissions
from ..db import lock_tenant
from ..models import MenuItem
from .access import ManageAccess, ReadAccess
from .common import BusDep, CamelModel, Id, SessionDep

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/tenants/{tenantId}")


def _no_nul(value: str) -> str:
    if "\x00" in value:
        raise ValueError("must not contain the null character")
    return value


def _link(value: str) -> str:
    """A path of the application or a web address: the caller turns it into a link, so
    nothing that a browser would run as code."""
    if any(c.isspace() or not c.isprintable() for c in value) or "\\" in value:
        raise ValueError("must not contain spaces, control characters or backslashes")
    if value.lower().startswith(("http://", "https://")):
        if urlsplit(value).netloc:
            return value
    elif value.startswith("/") and not value.startswith("//"):
        return value
    raise ValueError("must be a path starting with one '/', or an http or https address")


Description = Annotated[
    str, StringConstraints(max_length=200, pattern=r"\S"), AfterValidator(_no_nul)
]
Notes = Annotated[str, Field(max_length=2000), AfterValidator(_no_nul)]
Url = Annotated[str, Field(min_length=1, max_length=2000), AfterValidator(_link)]
Position = Annotated[int, Field(ge=0, le=menus.MAX_POSITION)]


class MenuItemCreate(CamelModel):
    description: Description
    parent_id: Id | None = Field(default=None, description="None: a top-level item")
    notes: Notes | None = None
    url: Url | None = Field(default=None, description="A path or an http(s) address")
    position: Position | None = Field(default=None, description="Default: after its siblings")


class MenuItemUpdate(CamelModel):
    # Without "| None": these may be left out, but not set to null.
    description: Description = None
    position: Position = None
    parent_id: Id | None = Field(default=None, description="`null` moves to the top level")
    notes: Notes | None = None
    url: Url | None = None


class MenuItemOut(CamelModel):
    id: str
    parent_id: str | None
    description: str
    notes: str | None
    url: str | None
    position: int
    role_ids: list[str]
    predefined: bool = Field(description="A default item: only notes and position can change")


class MenuTree(CamelModel):
    items: list[MenuItemOut]


class MenuEntry(CamelModel):
    id: str
    parent_id: str | None
    description: str
    url: str | None
    position: int
    accessible: bool = Field(description="False: shown only to reach an item below it")


class SubjectMenu(CamelModel):
    items: list[MenuEntry]


def _out(item: MenuItem, roles: dict[str, list[str]]) -> MenuItemOut:
    return MenuItemOut(
        id=item.id,
        parent_id=item.parent_id,
        description=item.description,
        notes=item.notes,
        url=item.url,
        position=item.position,
        role_ids=roles.get(item.id, []),
        predefined=item.predefined,
    )


@router.post(
    "/menu-items",
    status_code=201,
    response_model=MenuItemOut,
    operation_id="createMenuItem",
    summary="Add an item to the menu",
    tags=["menus"],
)
def create_menu_item(
    body: MenuItemCreate,
    principal: ManageAccess,
    tenant: TenantDep,
    session: SessionDep,
    bus: BusDep,
) -> MenuItemOut:
    """Requires scope `necsora-identity:admin`, or being in identity's `admin` group. At most 10
    levels and 1000 items."""
    item = menus.create(session, bus, tenant, **body.model_dump())
    session.commit()
    logger.info("Menu item created", extra={"menuItemId": item.id})
    return _out(item, {})


@router.get(
    "/menu-items",
    response_model=MenuTree,
    operation_id="listMenuItems",
    summary="Get the whole menu of a tenant",
    tags=["menus"],
)
def list_menu_items(principal: ReadAccess, tenant: TenantDep, session: SessionDep) -> MenuTree:
    """Requires scope `necsora-identity:read`, or being in identity's `admin` group. Every item,
    depth first."""
    roles = menus.roles_of(session, tenant)
    return MenuTree(items=[_out(item, roles) for item in menus.items_of(session, tenant)])


@router.get(
    "/menu-items/{menu_item_id}",
    response_model=MenuItemOut,
    operation_id="getMenuItem",
    summary="Get a menu item",
    tags=["menus"],
)
def get_menu_item(
    menu_item_id: Id, principal: ReadAccess, tenant: TenantDep, session: SessionDep
) -> MenuItemOut:
    """Requires scope `necsora-identity:read`, or being in identity's `admin` group."""
    item = menus.get_item(session, tenant, menu_item_id)
    return _out(item, menus.roles_of(session, tenant, item.id))


@router.patch(
    "/menu-items/{menu_item_id}",
    response_model=MenuItemOut,
    operation_id="updateMenuItem",
    summary="Change or move a menu item",
    tags=["menus"],
)
def update_menu_item(
    menu_item_id: Id,
    body: MenuItemUpdate,
    principal: ManageAccess,
    tenant: TenantDep,
    session: SessionDep,
    bus: BusDep,
) -> MenuItemOut:
    """Requires scope `necsora-identity:admin`, or being in identity's `admin` group. Only the
    fields sent change. Of a predefined item only `notes` and `position` can change."""
    changes = body.model_dump(include=body.model_fields_set)
    item = menus.update(session, bus, tenant, menu_item_id, changes)
    session.commit()
    return _out(item, menus.roles_of(session, tenant, item.id))


@router.delete(
    "/menu-items/{menu_item_id}",
    status_code=204,
    operation_id="deleteMenuItem",
    summary="Delete a menu item",
    tags=["menus"],
)
def delete_menu_item(
    menu_item_id: Id,
    principal: ManageAccess,
    tenant: TenantDep,
    session: SessionDep,
    bus: BusDep,
) -> Response:
    """Requires scope `necsora-identity:admin`, or being in identity's `admin` group. An item
    with items under it cannot be deleted, nor can a predefined item."""
    menus.delete_item(session, bus, tenant, menu_item_id)
    session.commit()
    logger.info("Menu item deleted", extra={"menuItemId": menu_item_id})
    return Response(status_code=204)


@router.put(
    "/menu-items/{menu_item_id}/roles/{role_id}",
    response_model=MenuItemOut,
    operation_id="addMenuItemRole",
    summary="Let the holders of a role see a menu item",
    tags=["menus"],
)
def add_menu_item_role(
    menu_item_id: Id,
    role_id: Id,
    principal: ManageAccess,
    tenant: TenantDep,
    session: SessionDep,
    bus: BusDep,
) -> MenuItemOut:
    """Requires scope `necsora-identity:admin`, or being in identity's `admin` group. Safe to
    repeat. The roles of a predefined item cannot be changed."""
    lock_tenant(session, tenant.customer_id, tenant.id)
    item = menus.get_item(session, tenant, menu_item_id)
    menus.check_not_default(item)
    # Locked, so that the role cannot be deleted in the meantime.
    permissions.get_role(session, tenant, role_id, lock=True)
    menus.add_role(session, bus, tenant, item, role_id)
    session.commit()
    return _out(item, menus.roles_of(session, tenant, item.id))


@router.delete(
    "/menu-items/{menu_item_id}/roles/{role_id}",
    status_code=204,
    operation_id="removeMenuItemRole",
    summary="Take a role away from a menu item",
    tags=["menus"],
)
def remove_menu_item_role(
    menu_item_id: Id,
    role_id: Id,
    principal: ManageAccess,
    tenant: TenantDep,
    session: SessionDep,
    bus: BusDep,
) -> Response:
    """Requires scope `necsora-identity:admin`, or being in identity's `admin` group. Safe to
    repeat. The roles of a predefined item cannot be changed."""
    lock_tenant(session, tenant.customer_id, tenant.id)
    item = menus.get_item(session, tenant, menu_item_id)
    menus.check_not_default(item)
    permissions.get_role(session, tenant, role_id)
    menus.remove_role(session, bus, tenant, item, role_id)
    session.commit()
    return Response(status_code=204)


@router.get(
    "/subjects/{subject_id}/menu",
    response_model=SubjectMenu,
    operation_id="getSubjectMenu",
    summary="Get the menu a user or an agent sees",
    tags=["menus"],
)
def get_subject_menu(
    subject_id: Id, principal: ReadAccess, tenant: TenantDep, session: SessionDep
) -> SubjectMenu:
    """Requires scope `necsora-identity:read`, or being in identity's `admin` group. The items
    with a role the subject holds today, and the items above them, without their URL unless
    the subject holds one of their roles too. Seeing an item grants no permission."""
    held = permissions.held_roles(session, tenant, subject_id)
    return SubjectMenu(
        items=[
            MenuEntry(
                id=item.id,
                parent_id=item.parent_id,
                description=item.description,
                url=item.url if accessible else None,
                position=item.position,
                accessible=accessible,
            )
            for item, accessible in menus.visible_to(session, tenant, held)
        ]
    )
