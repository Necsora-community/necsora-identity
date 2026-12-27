"""Profiles: named sets of roles, without HTTP.

Every function works inside the caller's transaction: nothing is committed here.
"""

from datetime import date

from necsora_core import Conflict, NotFound, Tenant
from necsora_core.events import EventBus
from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from . import COMPONENT, groups
from .api.common import in_tenant, now
from .models import (
    Profile,
    ProfileAssignment,
    ProfileRole,
    Role,
    key_of,
)

PROFILE_CREATED = f"com.necsora.{COMPONENT}.profile.created"
PROFILE_UPDATED = f"com.necsora.{COMPONENT}.profile.updated"
PROFILE_DELETED = f"com.necsora.{COMPONENT}.profile.deleted"
PROFILE_ASSIGNED = f"com.necsora.{COMPONENT}.profile.assigned"
PROFILE_UNASSIGNED = f"com.necsora.{COMPONENT}.profile.unassigned"


def publish(
    session: Session, bus: EventBus, tenant: Tenant, type_: str, profile_id: str, data: dict
) -> None:
    bus.publish(
        session,
        type_,
        {"profileId": profile_id, **data},
        subject=profile_id,
        customer_id=tenant.customer_id,
        tenant_id=tenant.id,
    )


def get_profile(session: Session, tenant: Tenant, profile_id: str, *, lock=False) -> Profile:
    query = select(Profile).where(Profile.id == profile_id)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    profile = session.scalar(query)
    if profile is None or (profile.customer_id, profile.tenant_id) != tenant.key:
        raise NotFound(f"Profile {profile_id} does not exist")
    return profile


def roles_of(session: Session, profile_ids: list[str]) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {profile_id: [] for profile_id in profile_ids}
    query = select(ProfileRole).where(ProfileRole.profile_id.in_(profile_ids))
    for row in session.scalars(query.order_by(ProfileRole.role_id)):
        out[row.profile_id].append(row.role_id)
    return out


def profile_data(session: Session, profile: Profile) -> dict:
    return {
        "name": profile.name,
        "validFrom": profile.valid_from.isoformat(),
        "validTo": profile.valid_to.isoformat() if profile.valid_to else None,
        "roleIds": roles_of(session, [profile.id])[profile.id],
    }


def publish_state(
    session: Session, bus: EventBus, tenant: Tenant, type_: str, profile: Profile
) -> None:
    publish(session, bus, tenant, type_, profile.id, profile_data(session, profile))


def has_role(session: Session, profile: Profile, role_id: str) -> bool:
    query = select(ProfileRole.id_profile_roles).where(
        ProfileRole.id_profiles == profile.id_profiles,
        ProfileRole.id_roles == key_of(Role, role_id),
    )
    return session.scalar(query) is not None


def find_assignment(
    session: Session, profile: Profile, subject_id: str
) -> ProfileAssignment | None:
    query = select(ProfileAssignment).where(
        ProfileAssignment.id_profiles == profile.id_profiles,
        ProfileAssignment.subject_id == subject_id,
    )
    return session.scalar(query)


def add_role(
    session: Session, bus: EventBus, tenant: Tenant, profile: Profile, role_id: str
) -> None:
    """``role_id`` must be a role of the tenant."""
    if has_role(session, profile, role_id):
        return
    session.add(
        ProfileRole(
            id_profiles=profile.id_profiles,
            id_roles=key_of(Role, role_id),
            customer_id=tenant.customer_id,
            tenant_id=tenant.id,
        )
    )
    session.flush()
    publish_state(session, bus, tenant, PROFILE_UPDATED, profile)


def remove_role(
    session: Session, bus: EventBus, tenant: Tenant, profile: Profile, role_id: str
) -> None:
    removed = session.execute(
        delete(ProfileRole).where(
            ProfileRole.id_profiles == profile.id_profiles,
            ProfileRole.id_roles == key_of(Role, role_id),
        )
    ).rowcount
    if removed:
        publish_state(session, bus, tenant, PROFILE_UPDATED, profile)


def remove_role_everywhere(session: Session, bus: EventBus, tenant: Tenant, role_id: str) -> None:
    """For a deleted role: it leaves every profile."""
    query = (
        select(Profile)
        .join(ProfileRole, ProfileRole.id_profiles == Profile.id_profiles)
        .where(in_tenant(ProfileRole, tenant), ProfileRole.role_id == role_id)
    )
    for profile in list(session.scalars(query.order_by(Profile.id))):
        remove_role(session, bus, tenant, profile, role_id)


def delete_profile(session: Session, bus: EventBus, tenant: Tenant, profile: Profile) -> None:
    """Delete a profile and its assignments. Only the deletion of the profile is published."""
    session.execute(
        delete(ProfileAssignment).where(ProfileAssignment.id_profiles == profile.id_profiles)
    )
    session.execute(delete(ProfileRole).where(ProfileRole.id_profiles == profile.id_profiles))
    if session.execute(delete(Profile).where(Profile.id == profile.id)).rowcount:
        publish(session, bus, tenant, PROFILE_DELETED, profile.id, {})


def assign(
    session: Session, bus: EventBus, tenant: Tenant, profile: Profile, subject_id: str
) -> ProfileAssignment:
    subject_type, subject = groups.find_subject(session, tenant, subject_id, lock=True)
    if subject_type != "group" and subject.status != "active":
        raise Conflict("Only an active user or agent can be given a profile")
    if existing := find_assignment(session, profile, subject_id):
        return existing
    assignment = ProfileAssignment(
        id_profiles=profile.id_profiles,
        subject_id=subject_id,
        subject_type=subject_type,
        customer_id=tenant.customer_id,
        tenant_id=tenant.id,
        assigned_at=now(),
    )
    session.add(assignment)
    session.flush()
    _publish_assignment(session, bus, tenant, PROFILE_ASSIGNED, assignment)
    return assignment


def unassign(
    session: Session, bus: EventBus, tenant: Tenant, profile: Profile, subject_id: str
) -> None:
    groups.find_subject(session, tenant, subject_id)
    assignment = find_assignment(session, profile, subject_id)
    if assignment is None:
        return
    removed = session.execute(
        delete(ProfileAssignment).where(
            ProfileAssignment.id_profiles == profile.id_profiles,
            ProfileAssignment.subject_id == subject_id,
        )
    ).rowcount
    if removed:
        _publish_assignment(session, bus, tenant, PROFILE_UNASSIGNED, assignment)


def unassign_all(session: Session, bus: EventBus, tenant: Tenant, subject_id: str) -> None:
    """For a deactivated user, a revoked agent or a deleted group."""
    query = select(ProfileAssignment).where(
        in_tenant(ProfileAssignment, tenant), ProfileAssignment.subject_id == subject_id
    )
    for assignment in list(session.scalars(query.order_by(ProfileAssignment.profile_id))):
        session.delete(assignment)
        _publish_assignment(session, bus, tenant, PROFILE_UNASSIGNED, assignment)


def _publish_assignment(
    session: Session, bus: EventBus, tenant: Tenant, type_: str, assignment: ProfileAssignment
) -> None:
    data = {"subjectId": assignment.subject_id, "subjectType": assignment.subject_type}
    publish(session, bus, tenant, type_, assignment.profile_id, data)


def valid_roles(
    session: Session, tenant: Tenant, subject_ids: list[str], on: date
) -> list[tuple[str, str, str]]:
    """(subject, profile, role) for the profiles valid on ``on`` given to any of the subjects."""
    query = (
        select(ProfileAssignment.subject_id, Profile.id, ProfileRole.role_id)
        .join(Profile, Profile.id_profiles == ProfileAssignment.id_profiles)
        .join(ProfileRole, ProfileRole.id_profiles == Profile.id_profiles)
        .where(
            in_tenant(ProfileAssignment, tenant),
            ProfileAssignment.subject_id.in_(subject_ids),
            Profile.valid_from <= on,
            or_(Profile.valid_to.is_(None), Profile.valid_to >= on),
        )
    )
    return [tuple(row) for row in session.execute(query)]
