"""Group inheritance, without HTTP: the graph rules and who is in a group because of them.

"A inherits from B" means that the members of A are members of B. Only the relations are
stored; inherited memberships are computed when read, so they follow additions, removals,
relations and validity dates with nothing to keep in step.

Membership passes only through groups valid on the date, the one where it starts included.
The group that receives it lists its members whether it is valid or not.

Every function works inside the caller's transaction: nothing is committed here.
"""

from collections.abc import Iterable
from datetime import date

from necsora_core import Conflict, Tenant
from necsora_core.events import EventBus
from sqlalchemy import Select, delete, or_, select
from sqlalchemy.orm import Session

from . import COMPONENT
from .api.common import in_tenant, now
from .db import lock_tenant
from .models import (
    Group,
    GroupInheritance,
    GroupMember,
    key_of,
)

CREATED = f"com.necsora.{COMPONENT}.group-inheritance.created"
DELETED = f"com.necsora.{COMPONENT}.group-inheritance.deleted"
MAX_LEVELS = 10  # relations in a chain

Graph = dict[str, set[str]]


def _graphs(session: Session, tenant: Tenant) -> tuple[Graph, Graph]:
    """The tenant's relations, as group -> inherited and as group -> inheriting."""
    inherited: Graph = {}
    inheriting: Graph = {}
    query = select(GroupInheritance.group_id, GroupInheritance.inherited_group_id).where(
        in_tenant(GroupInheritance, tenant)
    )
    for child, parent in session.execute(query):
        inherited.setdefault(child, set()).add(parent)
        inheriting.setdefault(parent, set()).add(child)
    return inherited, inheriting


def _valid_on(on: date):
    return (Group.valid_from <= on) & or_(Group.valid_to.is_(None), Group.valid_to >= on)


def _valid(session: Session, tenant: Tenant, group_ids: Iterable[str], on: date) -> set[str]:
    query = select(Group.id).where(
        in_tenant(Group, tenant), Group.id.in_(list(group_ids)), _valid_on(on)
    )
    return set(session.scalars(query))


def _walk(start: str, graph: Graph, allowed: set[str]) -> set[str]:
    """The groups reachable from ``start`` going only into ``allowed`` ones."""
    reached: set[str] = set()
    todo = [start]
    while todo:
        for group_id in graph.get(todo.pop(), ()):
            if group_id in allowed and group_id not in reached:
                reached.add(group_id)
                todo.append(group_id)
    return reached


def _longest(group_id: str, graph: Graph, memo: dict[str, int]) -> int:
    """Relations in the longest chain starting at the group. The graph has no cycles."""
    if group_id not in memo:
        steps = (1 + _longest(n, graph, memo) for n in graph.get(group_id, ()))
        memo[group_id] = max(steps, default=0)
    return memo[group_id]


# ---- Relations ----------------------------------------------------------------------------


def add(
    session: Session, bus: EventBus, tenant: Tenant, group_id: str, inherited_id: str
) -> GroupInheritance:
    """Make ``group_id`` inherit from ``inherited_id``, both groups of the tenant."""
    # Two requests could each pass the checks and together break the rules.
    lock_tenant(session, tenant.customer_id, tenant.id)
    if existing := find(session, tenant, group_id, inherited_id):
        return existing
    if group_id == inherited_id:
        raise Conflict("A group cannot inherit from itself")
    inherited, inheriting = _graphs(session, tenant)
    # Validity is ignored here: an expired group can become valid again.
    if group_id in _walk(inherited_id, inherited, set(inheriting)):
        raise Conflict("That would make a cycle: the group to inherit from already inherits")
    levels = _longest(group_id, inheriting, {}) + 1 + _longest(inherited_id, inherited, {})
    if levels > MAX_LEVELS:
        raise Conflict(f"That would make a chain of {levels} levels; the limit is {MAX_LEVELS}")
    relation = GroupInheritance(
        customer_id=tenant.customer_id,
        tenant_id=tenant.id,
        id_groups=key_of(Group, group_id),
        id_groups_inherited=key_of(Group, inherited_id),
        created_at=now(),
    )
    session.add(relation)
    session.flush()
    _publish(session, bus, tenant, CREATED, group_id, inherited_id)
    return relation


def find(
    session: Session, tenant: Tenant, group_id: str, inherited_id: str
) -> GroupInheritance | None:
    query = select(GroupInheritance).where(
        in_tenant(GroupInheritance, tenant),
        GroupInheritance.id_groups == key_of(Group, group_id),
        GroupInheritance.id_groups_inherited == key_of(Group, inherited_id),
    )
    return session.scalar(query)


def remove(
    session: Session, bus: EventBus, tenant: Tenant, group_id: str, inherited_id: str
) -> None:
    removed = session.execute(
        delete(GroupInheritance).where(
            in_tenant(GroupInheritance, tenant),
            GroupInheritance.id_groups == key_of(Group, group_id),
            GroupInheritance.id_groups_inherited == key_of(Group, inherited_id),
        )
    ).rowcount
    if removed:
        _publish(session, bus, tenant, DELETED, group_id, inherited_id)


def remove_all(session: Session, bus: EventBus, tenant: Tenant, group_id: str) -> None:
    """For a deleted group: the relations in both directions."""
    query = select(GroupInheritance).where(
        in_tenant(GroupInheritance, tenant),
        or_(
            GroupInheritance.group_id == group_id,
            GroupInheritance.inherited_group_id == group_id,
        ),
    )
    ordered = query.order_by(GroupInheritance.group_id, GroupInheritance.inherited_group_id)
    for relation in list(session.scalars(ordered)):
        # remove() publishes only what it deletes: the other group may be going too.
        remove(session, bus, tenant, relation.group_id, relation.inherited_group_id)


def _publish(
    session: Session,
    bus: EventBus,
    tenant: Tenant,
    type_: str,
    group_id: str,
    inherited_id: str,
) -> None:
    bus.publish(
        session,
        type_,
        {"groupId": group_id, "inheritedGroupId": inherited_id},
        subject=group_id,
        customer_id=tenant.customer_id,
        tenant_id=tenant.id,
    )


# ---- Memberships --------------------------------------------------------------------------


def contributors(session: Session, tenant: Tenant, group_id: str, on: date) -> set[str]:
    """The groups whose direct members are members of ``group_id``, itself included."""
    _, inheriting = _graphs(session, tenant)
    everyone = set().union(*inheriting.values()) if inheriting else set()
    return {group_id} | _walk(group_id, inheriting, _valid(session, tenant, everyone, on))


def members_page(
    session: Session, group_ids: set[str], limit: int, cursor: str | None
) -> tuple[list[tuple[str, list[GroupMember]]], str | None]:
    """A page of the distinct members of the groups, each with its direct memberships there."""
    query = select(GroupMember.member_id).where(GroupMember.group_id.in_(group_ids))
    if cursor:
        query = query.where(GroupMember.member_id > cursor)
    query = query.group_by(GroupMember.member_id).order_by(GroupMember.member_id)
    ids = list(session.scalars(query.limit(limit + 1)))
    page, more = ids[:limit], len(ids) > limit
    found: dict[str, list[GroupMember]] = {member_id: [] for member_id in page}
    rows = select(GroupMember).where(
        GroupMember.group_id.in_(group_ids), GroupMember.member_id.in_(page)
    )
    for row in session.scalars(rows.order_by(GroupMember.added_at, GroupMember.group_id)):
        found[row.member_id].append(row)
    return list(found.items()), page[-1] if more and page else None


def origins_of(session: Session, tenant: Tenant, member_id: str, on: date) -> dict[str, set[str]]:
    """The groups valid on ``on`` that the member is in, directly or by inheritance, each with
    the groups of the direct additions that put them there."""
    query = (
        select(Group.id)
        .join(GroupMember, GroupMember.id_groups == Group.id_groups)
        .where(in_tenant(GroupMember, tenant), GroupMember.member_id == member_id, _valid_on(on))
    )
    direct = list(session.scalars(query))
    inherited, _ = _graphs(session, tenant)
    parents = set().union(*inherited.values()) if inherited else set()
    valid = _valid(session, tenant, parents, on)
    out: dict[str, set[str]] = {}
    for start in direct:
        for group_id in {start} | _walk(start, inherited, valid):
            out.setdefault(group_id, set()).add(start)
    return out


def valid_groups_of(session: Session, tenant: Tenant, member_id: str, on: date) -> Select:
    """The groups that count for a member on ``on``."""
    return select(Group).where(Group.id.in_(list(origins_of(session, tenant, member_id, on))))
