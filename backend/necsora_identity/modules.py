"""What modules declare in a tenant, without HTTP.

Every function works inside the caller's transaction: nothing is committed here.
"""

from necsora_core import Tenant, new_ulid
from necsora_core.events import EventBus
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import groups
from .api.common import in_tenant, now
from .models import Group

NAME_LENGTH = 100
# Every module set up in a tenant has these, whatever it declares.
ALWAYS = ("admin", "users")


def module_groups(session: Session, tenant: Tenant, module: str) -> list[Group]:
    query = select(Group).where(in_tenant(Group, tenant), Group.module == module)
    return list(session.scalars(query.order_by(Group.id)))


def set_up_groups(
    session: Session, bus: EventBus, tenant: Tenant, module: str, names: list[str]
) -> list[Group]:
    """Make the module's predefined groups in the tenant exactly those named.

    ``admin`` and ``users`` are always there. ``names`` must not differ only in case. Returns
    the module's groups."""
    wanted = {name.casefold(): name for name in (*names, *ALWAYS)}
    present = {group.name_key: group for group in module_groups(session, tenant, module)}
    for key, group in present.items():
        if key not in wanted:
            _withdraw(session, bus, tenant, group)
    for key, name in wanted.items():
        if group := present.get(key):
            if group.name != name:
                group.name = name
                _publish(session, bus, tenant, groups.GROUP_UPDATED, group)
            continue
        created = now()
        group = Group(
            id=new_ulid(),
            customer_id=tenant.customer_id,
            tenant_id=tenant.id,
            module=module,
            name=name,
            name_key=key,
            valid_from=created.date(),
            created_at=created,
        )
        session.add(group)
        session.flush()
        _publish(session, bus, tenant, groups.GROUP_CREATED, group)
    return module_groups(session, tenant, module)


def remove_groups(session: Session, bus: EventBus, tenant: Tenant, module: str) -> None:
    for group in module_groups(session, tenant, module):
        _withdraw(session, bus, tenant, group)


def _publish(session: Session, bus: EventBus, tenant: Tenant, type_: str, group: Group) -> None:
    groups.publish(session, bus, tenant, type_, group.id, groups.group_data(group))


def _withdraw(session: Session, bus: EventBus, tenant: Tenant, group: Group) -> None:
    """Make a predefined group ordinary: it keeps its members and takes the module in its name."""
    name = free_name(session, tenant, Group, group.name, group.module)
    group.module, group.name, group.name_key = "", name, name.casefold()
    session.flush()
    _publish(session, bus, tenant, groups.GROUP_UPDATED, group)


def free_name(session: Session, tenant: Tenant, model, name: str, module: str) -> str:
    """``name (module)``, shortened to fit, numbered if an ordinary group or role (``model``)
    already has it."""
    number = 1
    while True:
        suffix = f" ({module})" + (f" {number}" if number > 1 else "")
        candidate = name[: NAME_LENGTH - len(suffix)].rstrip() + suffix
        taken = select(model.id).where(
            in_tenant(model, tenant), model.module == "", model.name_key == candidate.casefold()
        )
        if session.scalar(taken) is None:
            return candidate
        number += 1
