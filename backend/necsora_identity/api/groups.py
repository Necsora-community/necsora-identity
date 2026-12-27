"""Groups of users and agents, per application tenant.

A group belongs to one tenant and is valid from a day to an optional last day (UTC). Outside
those days it keeps its members, but does not count for them.
"""

import logging
from datetime import date, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Query, Response
from necsora_core import Conflict, Problem, TenantDep, new_ulid
from pydantic import Field, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from .. import groups, inheritance, permissions
from ..models import (
    Group,
    GroupInheritance,
    GroupMember,
    key_of,
)
from .access import ManageAccess, ReadAccess
from .common import (
    BusDep,
    CamelModel,
    Cursor,
    Id,
    Limit,
    SessionDep,
    in_tenant,
    now,
    paginate,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/tenants/{tenantId}")

Name = Annotated[str, Field(min_length=1, max_length=100)]


class GroupCreate(CamelModel):
    name: Name
    valid_from: date | None = Field(default=None, description="Defaults to today (UTC)")
    valid_to: date | None = Field(default=None, description="Last day; none: never expires")


class GroupUpdate(CamelModel):
    # Without "| None": these may be left out, but not set to null.
    name: Name = None
    valid_from: date = None
    valid_to: date | None = Field(default=None, description="`null` removes the end")


class GroupOut(CamelModel):
    id: str
    name: str
    module: str | None = Field(description="The module that predefined the group")
    predefined: bool
    valid_from: date
    valid_to: date | None
    created_at: datetime

    @field_validator("module", mode="before")
    @classmethod
    def _ordinary(cls, value: str | None) -> str | None:
        return value or None


class GroupPage(CamelModel):
    items: list[GroupOut]
    next_cursor: str | None = None


class MembershipOut(CamelModel):
    group_id: str
    member_id: str
    member_type: Literal["user", "agent"]
    added_at: datetime


class GroupMemberItem(MembershipOut):
    direct: bool = Field(description="Added to this group")
    via_group_ids: list[str] = Field(
        description="Other groups with a direct addition from which the membership comes"
    )


class MembershipPage(CamelModel):
    items: list[GroupMemberItem]
    next_cursor: str | None = None


class MemberGroupItem(GroupOut):
    direct: bool = Field(description="The member was added to this group")
    via_group_ids: list[str] = Field(
        description="Other groups with a direct addition from which the membership comes"
    )


class MemberGroupPage(CamelModel):
    items: list[MemberGroupItem]
    next_cursor: str | None = None


class InheritanceOut(CamelModel):
    group_id: str
    inherited_group_id: str
    created_at: datetime


class InheritancePage(CamelModel):
    items: list[InheritanceOut]
    next_cursor: str | None = None


def check_dates(valid_from: date, valid_to: date | None) -> None:
    if valid_to is not None and valid_to < valid_from:
        raise Problem(422, "invalid-dates", "Invalid dates", "The end date is before the start")


@router.post(
    "/groups",
    status_code=201,
    response_model=GroupOut,
    operation_id="createGroup",
    summary="Create a group",
    tags=["groups"],
)
def create_group(
    body: GroupCreate,
    principal: ManageAccess,
    tenant: TenantDep,
    session: SessionDep,
    bus: BusDep,
) -> Group:
    """Requires scope `necsora-identity:admin`, or being in identity's `admin` group. Names are
    unique in the tenant, ignoring case. Without `validFrom` the group is valid from today (UTC)."""
    created = now()
    valid_from = body.valid_from or created.date()
    check_dates(valid_from, body.valid_to)
    group = Group(
        id=new_ulid(),
        customer_id=tenant.customer_id,
        tenant_id=tenant.id,
        name=body.name,
        name_key=body.name.casefold(),
        valid_from=valid_from,
        valid_to=body.valid_to,
        created_at=created,
    )
    session.add(group)
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        raise Conflict(f"The tenant already has a group named '{body.name}'") from exc
    groups.publish(session, bus, tenant, groups.GROUP_CREATED, group.id, groups.group_data(group))
    session.commit()
    logger.info("Group created", extra={"groupId": group.id})
    return group


@router.get(
    "/groups",
    response_model=GroupPage,
    operation_id="listGroups",
    summary="List the groups of a tenant",
    tags=["groups"],
)
def list_groups(
    principal: ReadAccess,
    tenant: TenantDep,
    session: SessionDep,
    name: Annotated[str | None, Query(max_length=100)] = None,
    limit: Limit = 50,
    cursor: Cursor = None,
) -> GroupPage:
    """Requires scope `necsora-identity:read`, or being in identity's `admin` group. Expired groups
    are included."""
    query = select(Group).where(in_tenant(Group, tenant))
    if name:
        query = query.where(Group.name_key == name.casefold())
    rows, next_cursor = paginate(session, query, limit, cursor, Group.id)
    return GroupPage(items=[GroupOut.model_validate(r) for r in rows], next_cursor=next_cursor)


@router.get(
    "/groups/{group_id}",
    response_model=GroupOut,
    operation_id="getGroup",
    summary="Get a group",
    tags=["groups"],
)
def get_group(group_id: Id, principal: ReadAccess, tenant: TenantDep, session: SessionDep) -> Group:
    """Requires scope `necsora-identity:read`, or being in identity's `admin` group."""
    return groups.get_group(session, tenant, group_id)


@router.patch(
    "/groups/{group_id}",
    response_model=GroupOut,
    operation_id="updateGroup",
    summary="Rename a group or change its validity",
    tags=["groups"],
)
def update_group(
    group_id: Id,
    body: GroupUpdate,
    principal: ManageAccess,
    tenant: TenantDep,
    session: SessionDep,
    bus: BusDep,
) -> Group:
    """Requires scope `necsora-identity:admin`, or being in identity's `admin` group. Only the
    fields sent change; `"validTo": null` removes the end."""
    group = groups.get_group(session, tenant, group_id, lock=True)
    groups.check_not_predefined(group)
    before = groups.group_data(group)
    sent = body.model_fields_set
    if "name" in sent:
        group.name, group.name_key = body.name, body.name.casefold()
    if "valid_from" in sent:
        group.valid_from = body.valid_from
    if "valid_to" in sent:
        group.valid_to = body.valid_to
    check_dates(group.valid_from, group.valid_to)
    if groups.group_data(group) == before:
        return group
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        raise Conflict(f"The tenant already has a group named '{body.name}'") from exc
    groups.publish(session, bus, tenant, groups.GROUP_UPDATED, group.id, groups.group_data(group))
    session.commit()
    return group


@router.delete(
    "/groups/{group_id}",
    status_code=204,
    operation_id="deleteGroup",
    summary="Delete a group",
    tags=["groups"],
)
def delete_group(
    group_id: Id, principal: ManageAccess, tenant: TenantDep, session: SessionDep, bus: BusDep
) -> Response:
    """Requires scope `necsora-identity:admin`, or being in identity's `admin` group. Its members
    stay in the tenant."""
    group = groups.get_group(session, tenant, group_id, lock=True)
    groups.check_not_predefined(group)
    permissions.unassign_all(session, bus, tenant, group.id)
    inheritance.remove_all(session, bus, tenant, group.id)
    groups.delete_group(session, bus, tenant, group)
    session.commit()
    logger.info("Group deleted", extra={"groupId": group_id})
    return Response(status_code=204)


@router.get(
    "/groups/{group_id}/members",
    response_model=MembershipPage,
    operation_id="listGroupMembers",
    summary="List the members of a group",
    tags=["groups"],
)
def list_group_members(
    group_id: Id,
    principal: ReadAccess,
    tenant: TenantDep,
    session: SessionDep,
    limit: Limit = 50,
    cursor: Cursor = None,
) -> MembershipPage:
    """Requires scope `necsora-identity:read`, or being in identity's `admin` group. Direct and
    inherited members, whether the group is valid or not."""
    group = groups.get_group(session, tenant, group_id)
    sources = inheritance.contributors(session, tenant, group.id, now().date())
    rows, next_cursor = inheritance.members_page(session, sources, limit, cursor)
    items = []
    for member_id, memberships in rows:
        direct = [m for m in memberships if m.group_id == group.id]
        first = (direct or memberships)[0]
        items.append(
            GroupMemberItem(
                group_id=group.id,
                member_id=member_id,
                member_type=first.member_type,
                added_at=first.added_at,
                direct=bool(direct),
                via_group_ids=sorted(m.group_id for m in memberships if m.group_id != group.id),
            )
        )
    return MembershipPage(items=items, next_cursor=next_cursor)


@router.put(
    "/groups/{group_id}/members/{member_id}",
    response_model=MembershipOut,
    operation_id="addGroupMember",
    summary="Add a user or an agent to a group",
    tags=["groups"],
)
def add_group_member(
    group_id: Id,
    member_id: Id,
    principal: ManageAccess,
    tenant: TenantDep,
    session: SessionDep,
    bus: BusDep,
) -> GroupMember:
    """Requires scope `necsora-identity:admin`, or being in identity's `admin` group. Safe to
    repeat."""
    group = groups.get_group(session, tenant, group_id)
    try:
        membership = groups.add_member(session, bus, tenant, group, member_id)
        session.commit()
    except IntegrityError:
        # Someone else added the same member, or deleted the group, in the meantime.
        session.rollback()
        groups.get_group(session, tenant, group_id)
        query = select(GroupMember).where(
            GroupMember.id_groups == key_of(Group, group_id), GroupMember.member_id == member_id
        )
        membership = session.scalar(query)
        if membership is None:
            raise
    return membership


@router.delete(
    "/groups/{group_id}/members/{member_id}",
    status_code=204,
    operation_id="removeGroupMember",
    summary="Remove a member from a group",
    tags=["groups"],
)
def remove_group_member(
    group_id: Id,
    member_id: Id,
    principal: ManageAccess,
    tenant: TenantDep,
    session: SessionDep,
    bus: BusDep,
) -> Response:
    """Requires scope `necsora-identity:admin`, or being in identity's `admin` group. Safe to
    repeat."""
    group = groups.get_group(session, tenant, group_id)
    groups.remove_member(session, bus, tenant, group, member_id)
    session.commit()
    return Response(status_code=204)


@router.get(
    "/members/{member_id}/groups",
    response_model=MemberGroupPage,
    operation_id="listMemberGroups",
    summary="List the groups of a user or an agent",
    tags=["groups"],
)
def list_member_groups(
    member_id: Id,
    principal: ReadAccess,
    tenant: TenantDep,
    session: SessionDep,
    limit: Limit = 50,
    cursor: Cursor = None,
) -> MemberGroupPage:
    """Requires scope `necsora-identity:read`, or being in identity's `admin` group. Only the
    groups valid today, direct and inherited."""
    groups.find_member(session, tenant, member_id)
    origins = inheritance.origins_of(session, tenant, member_id, now().date())
    query = select(Group).where(Group.id.in_(list(origins)))
    rows, next_cursor = paginate(session, query, limit, cursor, Group.id)
    items = [
        MemberGroupItem(
            **GroupOut.model_validate(r).model_dump(),
            direct=r.id in origins[r.id],
            via_group_ids=sorted(origins[r.id] - {r.id}),
        )
        for r in rows
    ]
    return MemberGroupPage(items=items, next_cursor=next_cursor)


# ---- Inheritance --------------------------------------------------------------------------


@router.put(
    "/groups/{group_id}/inherited-groups/{inherited_group_id}",
    response_model=InheritanceOut,
    operation_id="addInheritedGroup",
    summary="Make a group inherit from another",
    tags=["groups"],
)
def add_inherited_group(
    group_id: Id,
    inherited_group_id: Id,
    principal: ManageAccess,
    tenant: TenantDep,
    session: SessionDep,
    bus: BusDep,
) -> GroupInheritance:
    """Requires scope `necsora-identity:admin`, or being in identity's `admin` group. Members of
    the group become members of the inherited one. No cycles, at most 10 levels. Safe to
    repeat."""
    groups.get_group(session, tenant, group_id)
    groups.get_group(session, tenant, inherited_group_id)
    try:
        relation = inheritance.add(session, bus, tenant, group_id, inherited_group_id)
        session.commit()
    except IntegrityError:
        # One of the groups was deleted in the meantime, or (SQLite) the relation just made.
        session.rollback()
        groups.get_group(session, tenant, group_id)
        groups.get_group(session, tenant, inherited_group_id)
        relation = inheritance.find(session, tenant, group_id, inherited_group_id)
        if relation is None:
            raise
    return relation


@router.delete(
    "/groups/{group_id}/inherited-groups/{inherited_group_id}",
    status_code=204,
    operation_id="removeInheritedGroup",
    summary="Stop a group inheriting from another",
    tags=["groups"],
)
def remove_inherited_group(
    group_id: Id,
    inherited_group_id: Id,
    principal: ManageAccess,
    tenant: TenantDep,
    session: SessionDep,
    bus: BusDep,
) -> Response:
    """Requires scope `necsora-identity:admin`, or being in identity's `admin` group. Safe to
    repeat."""
    groups.get_group(session, tenant, group_id)
    groups.get_group(session, tenant, inherited_group_id)
    inheritance.remove(session, bus, tenant, group_id, inherited_group_id)
    session.commit()
    return Response(status_code=204)


def _relations(session, tenant, limit, cursor, *, of, group_id, by) -> InheritancePage:
    group = groups.get_group(session, tenant, group_id)
    query = select(GroupInheritance).where(in_tenant(GroupInheritance, tenant), of == group.id)
    rows, next_cursor = paginate(session, query, limit, cursor, by)
    return InheritancePage(
        items=[InheritanceOut.model_validate(r) for r in rows], next_cursor=next_cursor
    )


@router.get(
    "/groups/{group_id}/inherited-groups",
    response_model=InheritancePage,
    operation_id="listInheritedGroups",
    summary="List the groups a group inherits from",
    tags=["groups"],
)
def list_inherited_groups(
    group_id: Id,
    principal: ReadAccess,
    tenant: TenantDep,
    session: SessionDep,
    limit: Limit = 50,
    cursor: Cursor = None,
) -> InheritancePage:
    """Requires scope `necsora-identity:read`, or being in identity's `admin` group. Direct
    relations only."""
    return _relations(
        session,
        tenant,
        limit,
        cursor,
        of=GroupInheritance.group_id,
        group_id=group_id,
        by=GroupInheritance.inherited_group_id,
    )


@router.get(
    "/groups/{group_id}/inheriting-groups",
    response_model=InheritancePage,
    operation_id="listInheritingGroups",
    summary="List the groups that inherit from a group",
    tags=["groups"],
)
def list_inheriting_groups(
    group_id: Id,
    principal: ReadAccess,
    tenant: TenantDep,
    session: SessionDep,
    limit: Limit = 50,
    cursor: Cursor = None,
) -> InheritancePage:
    """Requires scope `necsora-identity:read`, or being in identity's `admin` group. Direct
    relations only."""
    return _relations(
        session,
        tenant,
        limit,
        cursor,
        of=GroupInheritance.inherited_group_id,
        group_id=group_id,
        by=GroupInheritance.group_id,
    )
