"""The menu every tenant gets when identity is installed in it: ``admin``, with an item for each
administration area, seen by the holders of the role ``administrator``. Without HTTP.

Every function works inside the caller's transaction: nothing is committed here.
"""

from necsora_core import Tenant
from necsora_core.events import EventBus
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import COMPONENT, menus, modules, permissions
from .api.common import in_tenant
from .db import lock_tenant
from .models import MenuItem

ROLE = "administrator"
TOP = "admin"
AREAS = ("users", "agents", "groups", "roles", "profiles", "menu")


def set_up(session: Session, bus: EventBus, tenant: Tenant) -> None:
    """Create what is missing of the role, its assignment to identity's ``admin`` group and the
    default items, and put back what was changed. Identity's groups must exist. Safe to repeat."""
    lock_tenant(session, tenant.customer_id, tenant.id)
    (role,) = permissions.set_up_module(session, bus, tenant, COMPONENT, {}, {ROLE: set()})
    admins = next(
        group
        for group in modules.module_groups(session, tenant, COMPONENT)
        if group.name == "admin"
    )
    permissions.assign(session, bus, tenant, role, admins.id)

    query = select(MenuItem).where(in_tenant(MenuItem, tenant), MenuItem.default_key.is_not(None))
    present = {item.default_key: item for item in session.scalars(query)}

    def ensure(key, description, url, parent_id, position) -> str:
        item = present.get(key)
        if item is None:
            item = menus.insert_default(
                session,
                bus,
                tenant,
                default_key=key,
                description=description,
                parent_id=parent_id,
                url=url,
                position=position,
                role_id=role.id,
            )
        else:
            values = {"description": description, "url": url, "parent_id": parent_id}
            menus.restore_default(session, bus, tenant, item, values, role.id)
        return item.id

    top = ensure(TOP, TOP, None, None, None)
    for position, area in enumerate(AREAS):
        ensure(f"{TOP}.{area}", area, f"/admin/{area}", top, position)
