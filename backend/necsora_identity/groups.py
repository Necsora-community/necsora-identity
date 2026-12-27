"""Group membership rules, without HTTP, shared by the group operations and by deactivation.

Every function works inside the caller's transaction: nothing is committed here.
"""

from necsora_core import Conflict, NotFound, Tenant
from necsora_core.events import EventBus
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from . import COMPONENT, inheritance
from .api.common import in_tenant, now
from .models import AgentClient, Group, GroupMember, User

GROUP_CREATED = f"com.necsora.{COMPONENT}.group.created"
GROUP_UPDATED = f"com.necsora.{COMPONENT}.group.updated"
GROUP_DELETED = f"com.necsora.{COMPONENT}.group.deleted"
MEMBER_ADDED = f"com.necsora.{COMPONENT}.group.member-added"
MEMBER_REMOVED = f"com.necsora.{COMPONENT}.group.member-removed"


def publish(
    session: Session, bus: EventBus, tenant: Tenant, type_: str, group_id: str, data: dict
) -> None:
    bus.publish(
        session,
        type_,
        {"groupId": group_id, **data},
        subject=group_id,
        customer_id=tenant.customer_id,
        tenant_id=tenant.id,
    )


def _publish_member(
    session: Session, bus: EventBus, tenant: Tenant, type_: str, membership: GroupMember
) -> None:
    data = {"memberId": membership.member_id, "memberType": membership.member_type}
    publish(session, bus, tenant, type_, membership.group_id, data)


def group_data(group: Group) -> dict:
    return {
        "name": group.name,
        "module": group.module or None,
        "validFrom": group.valid_from.isoformat(),
        "validTo": group.valid_to.isoformat() if group.valid_to else None,
    }


def check_not_predefined(group: Group) -> None:
    if group.predefined:
        raise Conflict(
            f"Group {group.id} is predefined by the module '{group.module}': "
            "it cannot be changed or deleted"
        )


def get_group(session: Session, tenant: Tenant, group_id: str, *, lock: bool = False) -> Group:
    query = select(Group).where(Group.id == group_id)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    group = session.scalar(query)
    if group is None or (group.customer_id, group.tenant_id) != tenant.key:
        raise NotFound(f"Group {group_id} does not exist")
    return group


def find_member(
    session: Session, tenant: Tenant, member_id: str, *, lock: bool = False
) -> tuple[str, User | AgentClient]:
    """The user or agent of the tenant with this id, and which of the two it is.

    With ``lock`` its row stays locked until the transaction ends, so that it cannot be
    deactivated or revoked while it is being added to a group."""
    for member_type, model in (("user", User), ("agent", AgentClient)):
        query = select(model).where(in_tenant(model, tenant), model.id == member_id)
        if lock:
            query = query.with_for_update().execution_options(populate_existing=True)
        if found := session.scalar(query):
            return member_type, found
    raise NotFound(f"Member {member_id} does not exist")


def find_subject(
    session: Session, tenant: Tenant, subject_id: str, *, lock: bool = False
) -> tuple[str, object]:
    """The user, agent or group of the tenant with this id, and which of the three it is."""
    try:
        return find_member(session, tenant, subject_id, lock=lock)
    except NotFound:
        try:
            return "group", get_group(session, tenant, subject_id, lock=lock)
        except NotFound:
            raise NotFound(f"Subject {subject_id} does not exist") from None


def _membership(session: Session, group: Group, member_id: str) -> GroupMember | None:
    query = select(GroupMember).where(
        GroupMember.id_groups == group.id_groups, GroupMember.member_id == member_id
    )
    return session.scalar(query)


def add_member(
    session: Session, bus: EventBus, tenant: Tenant, group: Group, member_id: str
) -> GroupMember:
    member_type, member = find_member(session, tenant, member_id, lock=True)
    if member.status != "active":
        raise Conflict("Only an active user or agent can be added to a group")
    if existing := _membership(session, group, member_id):
        return existing
    membership = GroupMember(
        id_groups=group.id_groups,
        member_id=member_id,
        member_type=member_type,
        customer_id=tenant.customer_id,
        tenant_id=tenant.id,
        added_at=now(),
    )
    session.add(membership)
    session.flush()
    _publish_member(session, bus, tenant, MEMBER_ADDED, membership)
    return membership


def remove_member(
    session: Session, bus: EventBus, tenant: Tenant, group: Group, member_id: str
) -> None:
    find_member(session, tenant, member_id)
    membership = _membership(session, group, member_id)
    if membership is None:
        _check_not_inherited(session, tenant, group, member_id)
        return
    # The row count tells whether this request is the one that removed it.
    removed = session.execute(
        delete(GroupMember).where(
            GroupMember.id_groups == group.id_groups, GroupMember.member_id == member_id
        )
    ).rowcount
    if removed:
        _publish_member(session, bus, tenant, MEMBER_REMOVED, membership)


def delete_group(session: Session, bus: EventBus, tenant: Tenant, group: Group) -> None:
    """Delete a group and its memberships. Only the deletion of the group is published."""
    session.execute(delete(GroupMember).where(GroupMember.id_groups == group.id_groups))
    if session.execute(delete(Group).where(Group.id == group.id)).rowcount:
        publish(session, bus, tenant, GROUP_DELETED, group.id, {})


def _check_not_inherited(session: Session, tenant: Tenant, group: Group, member_id: str) -> None:
    query = select(GroupMember.group_id).where(
        GroupMember.member_id == member_id,
        GroupMember.group_id.in_(inheritance.contributors(session, tenant, group.id, now().date())),
    )
    if origins := sorted(session.scalars(query)):
        raise Conflict(
            "The membership is inherited; remove the member from where it was added: "
            + ", ".join(origins)
        )


def remove_from_all_groups(session: Session, bus: EventBus, tenant: Tenant, member_id: str) -> None:
    """For a deactivated user or a revoked agent."""
    query = select(GroupMember).where(
        in_tenant(GroupMember, tenant), GroupMember.member_id == member_id
    )
    for membership in list(session.scalars(query.order_by(GroupMember.group_id))):
        session.delete(membership)
        _publish_member(session, bus, tenant, MEMBER_REMOVED, membership)
