"""Profiles, their roles and assignments, per application tenant.

A profile is valid from a day to an optional last day (UTC). Outside those days it keeps its
roles and assignments, but grants nothing.
"""

import logging
from datetime import date, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Query, Response
from necsora_core import Conflict, TenantDep, new_ulid
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from .. import permissions, profiles
from ..models import Profile, ProfileAssignment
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
from .groups import Name, check_dates

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/tenants/{tenantId}")


class ProfileCreate(CamelModel):
    name: Name
    valid_from: date | None = Field(default=None, description="Defaults to today (UTC)")
    valid_to: date | None = Field(default=None, description="Last day; none: never expires")


class ProfileUpdate(CamelModel):
    # Without "| None": these may be left out, but not set to null.
    name: Name = None
    valid_from: date = None
    valid_to: date | None = Field(default=None, description="`null` removes the end")


class ProfileOut(CamelModel):
    id: str
    name: str
    valid_from: date
    valid_to: date | None
    role_ids: list[str]
    created_at: datetime


class ProfilePage(CamelModel):
    items: list[ProfileOut]
    next_cursor: str | None = None


class ProfileAssignmentOut(CamelModel):
    profile_id: str
    subject_id: str
    subject_type: Literal["user", "agent", "group"]
    assigned_at: datetime


class ProfileAssignmentPage(CamelModel):
    items: list[ProfileAssignmentOut]
    next_cursor: str | None = None


def _out(session, rows: list[Profile]) -> list[ProfileOut]:
    role_ids = profiles.roles_of(session, [p.id for p in rows])
    return [
        ProfileOut(
            id=p.id,
            name=p.name,
            valid_from=p.valid_from,
            valid_to=p.valid_to,
            role_ids=role_ids[p.id],
            created_at=p.created_at,
        )
        for p in rows
    ]


@router.post(
    "/profiles",
    status_code=201,
    response_model=ProfileOut,
    operation_id="createProfile",
    summary="Create a profile",
    tags=["profiles"],
)
def create_profile(
    body: ProfileCreate,
    principal: ManageAccess,
    tenant: TenantDep,
    session: SessionDep,
    bus: BusDep,
) -> ProfileOut:
    """Requires scope `necsora-identity:admin`, or being in identity's `admin` group. Names are
    unique in the tenant, ignoring case. Without `validFrom` it is valid from today (UTC)."""
    created = now()
    valid_from = body.valid_from or created.date()
    check_dates(valid_from, body.valid_to)
    profile = Profile(
        id=new_ulid(),
        customer_id=tenant.customer_id,
        tenant_id=tenant.id,
        name=body.name,
        name_key=body.name.casefold(),
        valid_from=valid_from,
        valid_to=body.valid_to,
        created_at=created,
    )
    session.add(profile)
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        raise Conflict(f"The tenant already has a profile named '{body.name}'") from exc
    profiles.publish_state(session, bus, tenant, profiles.PROFILE_CREATED, profile)
    session.commit()
    logger.info("Profile created", extra={"profileId": profile.id})
    return _out(session, [profile])[0]


@router.get(
    "/profiles",
    response_model=ProfilePage,
    operation_id="listProfiles",
    summary="List the profiles of a tenant",
    tags=["profiles"],
)
def list_profiles(
    principal: ReadAccess,
    tenant: TenantDep,
    session: SessionDep,
    name: Annotated[str | None, Query(max_length=100)] = None,
    limit: Limit = 50,
    cursor: Cursor = None,
) -> ProfilePage:
    """Requires scope `necsora-identity:read`, or being in identity's `admin` group. Expired
    profiles are included."""
    query = select(Profile).where(in_tenant(Profile, tenant))
    if name:
        query = query.where(Profile.name_key == name.casefold())
    rows, next_cursor = paginate(session, query, limit, cursor, Profile.id)
    return ProfilePage(items=_out(session, rows), next_cursor=next_cursor)


@router.get(
    "/profiles/{profile_id}",
    response_model=ProfileOut,
    operation_id="getProfile",
    summary="Get a profile",
    tags=["profiles"],
)
def get_profile(
    profile_id: Id, principal: ReadAccess, tenant: TenantDep, session: SessionDep
) -> ProfileOut:
    """Requires scope `necsora-identity:read`, or being in identity's `admin` group."""
    return _out(session, [profiles.get_profile(session, tenant, profile_id)])[0]


@router.patch(
    "/profiles/{profile_id}",
    response_model=ProfileOut,
    operation_id="updateProfile",
    summary="Rename a profile or change its validity",
    tags=["profiles"],
)
def update_profile(
    profile_id: Id,
    body: ProfileUpdate,
    principal: ManageAccess,
    tenant: TenantDep,
    session: SessionDep,
    bus: BusDep,
) -> ProfileOut:
    """Requires scope `necsora-identity:admin`, or being in identity's `admin` group. Only the
    fields sent change; `"validTo": null` removes the end."""
    profile = profiles.get_profile(session, tenant, profile_id, lock=True)
    before = profiles.profile_data(session, profile)
    sent = body.model_fields_set
    if "name" in sent:
        profile.name, profile.name_key = body.name, body.name.casefold()
    if "valid_from" in sent:
        profile.valid_from = body.valid_from
    if "valid_to" in sent:
        profile.valid_to = body.valid_to
    check_dates(profile.valid_from, profile.valid_to)
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        raise Conflict(f"The tenant already has a profile named '{body.name}'") from exc
    if profiles.profile_data(session, profile) != before:
        profiles.publish_state(session, bus, tenant, profiles.PROFILE_UPDATED, profile)
    session.commit()
    return _out(session, [profile])[0]


@router.delete(
    "/profiles/{profile_id}",
    status_code=204,
    operation_id="deleteProfile",
    summary="Delete a profile",
    tags=["profiles"],
)
def delete_profile(
    profile_id: Id, principal: ManageAccess, tenant: TenantDep, session: SessionDep, bus: BusDep
) -> Response:
    """Requires scope `necsora-identity:admin`, or being in identity's `admin` group. Its
    assignments are dropped; its roles stay."""
    profile = profiles.get_profile(session, tenant, profile_id, lock=True)
    profiles.delete_profile(session, bus, tenant, profile)
    session.commit()
    logger.info("Profile deleted", extra={"profileId": profile_id})
    return Response(status_code=204)


@router.put(
    "/profiles/{profile_id}/roles/{role_id}",
    response_model=ProfileOut,
    operation_id="addProfileRole",
    summary="Put a role in a profile",
    tags=["profiles"],
)
def add_profile_role(
    profile_id: Id,
    role_id: Id,
    principal: ManageAccess,
    tenant: TenantDep,
    session: SessionDep,
    bus: BusDep,
) -> ProfileOut:
    """Requires scope `necsora-identity:admin`, or being in identity's `admin` group. Safe to
    repeat."""
    profile = profiles.get_profile(session, tenant, profile_id, lock=True)
    permissions.get_role(session, tenant, role_id)
    try:
        profiles.add_role(session, bus, tenant, profile, role_id)
        session.commit()
    except IntegrityError:
        # The role or the profile went, or someone else added the role, in the meantime.
        session.rollback()
        profile = profiles.get_profile(session, tenant, profile_id)
        permissions.get_role(session, tenant, role_id)
        if not profiles.has_role(session, profile, role_id):
            raise
    return _out(session, [profile])[0]


@router.delete(
    "/profiles/{profile_id}/roles/{role_id}",
    status_code=204,
    operation_id="removeProfileRole",
    summary="Take a role out of a profile",
    tags=["profiles"],
)
def remove_profile_role(
    profile_id: Id,
    role_id: Id,
    principal: ManageAccess,
    tenant: TenantDep,
    session: SessionDep,
    bus: BusDep,
) -> Response:
    """Requires scope `necsora-identity:admin`, or being in identity's `admin` group. Safe to
    repeat."""
    profile = profiles.get_profile(session, tenant, profile_id, lock=True)
    permissions.get_role(session, tenant, role_id)
    profiles.remove_role(session, bus, tenant, profile, role_id)
    session.commit()
    return Response(status_code=204)


@router.put(
    "/profiles/{profile_id}/assignments/{subject_id}",
    response_model=ProfileAssignmentOut,
    operation_id="assignProfile",
    summary="Give a profile to a user, an agent or a group",
    tags=["profiles"],
)
def assign_profile(
    profile_id: Id,
    subject_id: Id,
    principal: ManageAccess,
    tenant: TenantDep,
    session: SessionDep,
    bus: BusDep,
) -> ProfileAssignment:
    """Requires scope `necsora-identity:admin`, or being in identity's `admin` group. Safe to
    repeat."""
    profile = profiles.get_profile(session, tenant, profile_id)
    try:
        assignment = profiles.assign(session, bus, tenant, profile, subject_id)
        session.commit()
    except IntegrityError:
        # Someone else made the same assignment, or deleted the profile, in the meantime.
        session.rollback()
        profiles.get_profile(session, tenant, profile_id)
        profile = profiles.get_profile(session, tenant, profile_id)
        assignment = profiles.find_assignment(session, profile, subject_id)
        if assignment is None:
            raise
    return assignment


@router.delete(
    "/profiles/{profile_id}/assignments/{subject_id}",
    status_code=204,
    operation_id="unassignProfile",
    summary="Take a profile away from a user, an agent or a group",
    tags=["profiles"],
)
def unassign_profile(
    profile_id: Id,
    subject_id: Id,
    principal: ManageAccess,
    tenant: TenantDep,
    session: SessionDep,
    bus: BusDep,
) -> Response:
    """Requires scope `necsora-identity:admin`, or being in identity's `admin` group. Safe to
    repeat."""
    profile = profiles.get_profile(session, tenant, profile_id)
    profiles.unassign(session, bus, tenant, profile, subject_id)
    session.commit()
    return Response(status_code=204)


@router.get(
    "/profiles/{profile_id}/assignments",
    response_model=ProfileAssignmentPage,
    operation_id="listProfileAssignments",
    summary="List who has a profile",
    tags=["profiles"],
)
def list_profile_assignments(
    profile_id: Id,
    principal: ReadAccess,
    tenant: TenantDep,
    session: SessionDep,
    limit: Limit = 50,
    cursor: Cursor = None,
) -> ProfileAssignmentPage:
    """Requires scope `necsora-identity:read`, or being in identity's `admin` group."""
    profile = profiles.get_profile(session, tenant, profile_id)
    query = select(ProfileAssignment).where(ProfileAssignment.id_profiles == profile.id_profiles)
    rows, next_cursor = paginate(session, query, limit, cursor, ProfileAssignment.subject_id)
    return ProfileAssignmentPage(
        items=[ProfileAssignmentOut.model_validate(r) for r in rows], next_cursor=next_cursor
    )
