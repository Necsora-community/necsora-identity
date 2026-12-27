"""Menus: a tree of items per tenant, each seen by the holders of its roles. Without HTTP.

Every function works inside the caller's transaction: nothing is committed here. The changes
that depend on other rows take the tenant lock, so that two cannot together break the rules.
"""

from collections import defaultdict
from collections.abc import Iterable

from necsora_core import Conflict, NotFound, Tenant, new_ulid
from necsora_core.events import EventBus
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from . import COMPONENT
from .api.common import in_tenant, now
from .db import lock_tenant
from .models import (
    MenuItem,
    MenuItemRole,
    Role,
    key_of,
)

CREATED = f"com.necsora.{COMPONENT}.menu-item.created"
UPDATED = f"com.necsora.{COMPONENT}.menu-item.updated"
DELETED = f"com.necsora.{COMPONENT}.menu-item.deleted"

MAX_ITEMS = 1000  # the tree is returned whole
MAX_LEVELS = 10
MAX_POSITION = 1_000_000


# ---- Reading ------------------------------------------------------------------------------


def get_item(session: Session, tenant: Tenant, item_id: str) -> MenuItem:
    item = session.scalar(select(MenuItem).where(MenuItem.id == item_id))
    if item is None or (item.customer_id, item.tenant_id) != tenant.key:
        raise NotFound(f"Menu item {item_id} does not exist")
    return item


def items_of(session: Session, tenant: Tenant) -> list[MenuItem]:
    """All the items of the tenant, depth first; siblings by position, then id."""
    children = _children(session, tenant)
    ordered: list[MenuItem] = []
    todo = list(reversed(children[None]))
    while todo:
        item = todo.pop()
        ordered.append(item)
        todo += reversed(children[item.id])
    return ordered


def roles_of(session: Session, tenant: Tenant, item_id: str | None = None) -> dict[str, list[str]]:
    """The roles of each item, or of ``item_id`` alone."""
    query = select(MenuItemRole).where(in_tenant(MenuItemRole, tenant))
    if item_id:
        query = query.where(MenuItemRole.menu_item_id == item_id)
    out: dict[str, list[str]] = defaultdict(list)
    for row in session.scalars(query.order_by(MenuItemRole.role_id)):
        out[row.menu_item_id].append(row.role_id)
    return out


def visible_to(
    session: Session, tenant: Tenant, role_ids: Iterable[str]
) -> list[tuple[MenuItem, bool]]:
    """The menu of who holds ``role_ids``: the items with one of them and their ancestors, depth
    first. The flag is False for an ancestor shown only to reach an item below it."""
    held = set(role_ids)
    items = items_of(session, tenant)
    roles = roles_of(session, tenant)
    by_id = {item.id: item for item in items}
    visible = {item.id for item in items if held.intersection(roles.get(item.id, ()))}
    shown = set(visible)
    for item_id in visible:
        parent = by_id[item_id].parent_id
        while parent and parent not in shown:
            shown.add(parent)
            parent = by_id[parent].parent_id
    return [(item, item.id in visible) for item in items if item.id in shown]


def _children(session: Session, tenant: Tenant) -> defaultdict[str | None, list[MenuItem]]:
    query = select(MenuItem).where(in_tenant(MenuItem, tenant))
    children: defaultdict[str | None, list[MenuItem]] = defaultdict(list)
    for item in session.scalars(query.order_by(MenuItem.position, MenuItem.id)):
        children[item.parent_id].append(item)
    return children


# ---- Default items ------------------------------------------------------------------------


def check_not_default(item: MenuItem) -> None:
    if item.predefined:
        raise Conflict(
            f"Menu item {item.id} is a default item: only its notes and position can change, "
            "and it cannot be deleted"
        )


def insert_default(
    session: Session,
    bus: EventBus,
    tenant: Tenant,
    *,
    default_key: str,
    description: str,
    parent_id: str | None,
    url: str | None,
    position: int | None,
    role_id: str,
) -> MenuItem:
    """Create a default item already with its role. ``MAX_ITEMS`` does not stop it: a full
    tenant must still be able to upgrade."""
    if position is None:
        position = _next_position(session, tenant, parent_id)
    item = MenuItem(
        id=new_ulid(),
        customer_id=tenant.customer_id,
        tenant_id=tenant.id,
        default_key=default_key,
        id_menu_items_parent=_parent_key(parent_id),
        description=description,
        url=url,
        position=position,
        created_at=now(),
    )
    session.add(item)
    session.flush()
    session.add(_link(tenant, item, role_id))
    session.flush()
    _publish_state(session, bus, tenant, CREATED, item)
    return item


def restore_default(
    session: Session, bus: EventBus, tenant: Tenant, item: MenuItem, values: dict, role_id: str
) -> None:
    """Put a default item back to ``values`` and its one role; notes and position are kept."""
    changed = {name: value for name, value in values.items() if getattr(item, name) != value}
    relink = roles_of(session, tenant, item.id).get(item.id, []) != [role_id]
    if not changed and not relink:
        return
    _apply(item, changed)
    if relink:
        session.execute(
            delete(MenuItemRole).where(MenuItemRole.id_menu_items == item.id_menu_items)
        )
        session.add(_link(tenant, item, role_id))
    _save(session, item)
    _publish_state(session, bus, tenant, UPDATED, item)


# ---- Events -------------------------------------------------------------------------------


def _data(session: Session, tenant: Tenant, item: MenuItem) -> dict:
    # Notes are for administrators: they are not published.
    return {
        "parentId": item.parent_id,
        "description": item.description,
        "url": item.url,
        "position": item.position,
        "roleIds": roles_of(session, tenant, item.id).get(item.id, []),
    }


def _publish(
    session: Session, bus: EventBus, tenant: Tenant, type_: str, item_id: str, data: dict
) -> None:
    bus.publish(
        session,
        type_,
        {"menuItemId": item_id, **data},
        subject=item_id,
        customer_id=tenant.customer_id,
        tenant_id=tenant.id,
    )


def _publish_state(
    session: Session, bus: EventBus, tenant: Tenant, type_: str, item: MenuItem
) -> None:
    _publish(session, bus, tenant, type_, item.id, _data(session, tenant, item))


# ---- The tree -----------------------------------------------------------------------------


def _check_levels(session: Session, tenant: Tenant, parent_id: str, height: int, moved=None):
    """A subtree of ``height`` levels can go under ``parent_id``, which exists and is not
    ``moved`` or one of its descendants."""
    depth = 0
    above: str | None = parent_id
    while above:
        if above == moved:
            raise Conflict("A menu item cannot be under itself or one of its descendants")
        above = get_item(session, tenant, above).parent_id
        depth += 1
    if depth + height > MAX_LEVELS:
        raise Conflict(f"A menu can have at most {MAX_LEVELS} levels")


def _height(children: dict[str | None, list[MenuItem]], item_id: str) -> int:
    below = children.get(item_id, [])
    return 1 + max((_height(children, child.id) for child in below), default=0)


def _next_position(session: Session, tenant: Tenant, parent_id: str | None) -> int:
    last = session.scalar(
        select(func.max(MenuItem.position)).where(
            in_tenant(MenuItem, tenant), MenuItem.parent_id.is_not_distinct_from(parent_id)
        )
    )
    return 0 if last is None else min(last + 1, MAX_POSITION)


def create(
    session: Session,
    bus: EventBus,
    tenant: Tenant,
    *,
    description: str,
    parent_id: str | None,
    notes: str | None,
    url: str | None,
    position: int | None,
) -> MenuItem:
    lock_tenant(session, tenant.customer_id, tenant.id)
    count = select(func.count()).select_from(MenuItem).where(in_tenant(MenuItem, tenant))
    if session.scalar(count) >= MAX_ITEMS:
        raise Conflict(f"A tenant can have at most {MAX_ITEMS} menu items")
    if parent_id:
        _check_levels(session, tenant, parent_id, 1)
    if position is None:
        position = _next_position(session, tenant, parent_id)
    item = MenuItem(
        id=new_ulid(),
        customer_id=tenant.customer_id,
        tenant_id=tenant.id,
        id_menu_items_parent=_parent_key(parent_id),
        description=description,
        notes=notes,
        url=url,
        position=position,
        created_at=now(),
    )
    session.add(item)
    session.flush()
    _publish_state(session, bus, tenant, CREATED, item)
    return item


def update(
    session: Session, bus: EventBus, tenant: Tenant, item_id: str, changes: dict
) -> MenuItem:
    """``changes`` maps the attributes to set to their new values."""
    lock_tenant(session, tenant.customer_id, tenant.id)
    item = get_item(session, tenant, item_id)
    changed = {name: value for name, value in changes.items() if getattr(item, name) != value}
    if not changed:
        return item
    if changed.keys() & {"description", "url", "parent_id"}:
        check_not_default(item)
    if parent_id := changed.get("parent_id"):
        height = _height(_children(session, tenant), item.id)
        _check_levels(session, tenant, parent_id, height, moved=item.id)
    _apply(item, changed)
    _save(session, item)
    _publish_state(session, bus, tenant, UPDATED, item)
    return item


def delete_item(session: Session, bus: EventBus, tenant: Tenant, item_id: str) -> None:
    lock_tenant(session, tenant.customer_id, tenant.id)
    item = get_item(session, tenant, item_id)
    check_not_default(item)
    child = select(MenuItem.id).where(in_tenant(MenuItem, tenant), MenuItem.parent_id == item.id)
    if session.scalar(child.limit(1)):
        raise Conflict("Move or delete the items under this one first")
    session.execute(delete(MenuItemRole).where(MenuItemRole.id_menu_items == item.id_menu_items))
    session.delete(item)
    _publish(session, bus, tenant, DELETED, item.id, {})


# ---- Roles --------------------------------------------------------------------------------


def _parent_key(parent_id: str | None):
    return key_of(MenuItem, parent_id) if parent_id else None


def _apply(item: MenuItem, changed: dict) -> None:
    for name, value in changed.items():
        if name == "parent_id":
            item.id_menu_items_parent = _parent_key(value)
        else:
            setattr(item, name, value)


def _save(session: Session, item: MenuItem) -> None:
    session.flush()
    session.expire(item, ["parent_id"])  # read again from the new reference


def _link(tenant: Tenant, item: MenuItem, role_id: str) -> MenuItemRole:
    return MenuItemRole(
        id_menu_items=item.id_menu_items,
        id_roles=key_of(Role, role_id),
        customer_id=tenant.customer_id,
        tenant_id=tenant.id,
    )


def has_role(session: Session, item: MenuItem, role_id: str) -> bool:
    query = select(MenuItemRole.id_menu_item_roles).where(
        MenuItemRole.id_menu_items == item.id_menu_items,
        MenuItemRole.id_roles == key_of(Role, role_id),
    )
    return session.scalar(query) is not None


def add_role(session: Session, bus: EventBus, tenant: Tenant, item: MenuItem, role_id: str) -> None:
    """``role_id`` must be a role of the tenant, and the tenant lock already taken."""
    if has_role(session, item, role_id):
        return
    session.add(_link(tenant, item, role_id))
    session.flush()
    _publish_state(session, bus, tenant, UPDATED, item)


def remove_role(
    session: Session, bus: EventBus, tenant: Tenant, item: MenuItem, role_id: str
) -> None:
    removed = session.execute(
        delete(MenuItemRole).where(
            MenuItemRole.id_menu_items == item.id_menu_items,
            MenuItemRole.id_roles == key_of(Role, role_id),
        )
    ).rowcount
    if removed:
        _publish_state(session, bus, tenant, UPDATED, item)


def remove_role_everywhere(session: Session, bus: EventBus, tenant: Tenant, role_id: str) -> None:
    """For a deleted role: it leaves every menu item."""
    query = (
        select(MenuItem)
        .join(MenuItemRole, MenuItemRole.id_menu_items == MenuItem.id_menu_items)
        .where(in_tenant(MenuItemRole, tenant), MenuItemRole.role_id == role_id)
    )
    for item in list(session.scalars(query.order_by(MenuItem.id))):
        remove_role(session, bus, tenant, item, role_id)
