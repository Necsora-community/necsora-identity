"""Organizations, users, memberships and agent clients.

This component is the directory of an installation: who exists, what role they have in each
organization and which agents act for them. It does not issue tokens: sign-in and token
issuing belong to an external identity provider, whose ``sub`` is stored in
``User.externalSubject`` so other components can resolve a token to a person.
"""

import logging
from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Request, Response
from necsora_core import Conflict, NotFound, Principal, new_ulid, require_scopes
from necsora_core.events import EventBus
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator
from pydantic.alias_generators import to_camel
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import COMPONENT
from ..db import get_session
from ..models import AgentClient, Membership, Organization, User

logger = logging.getLogger(__name__)

router = APIRouter()

CanRead = Annotated[Principal, Depends(require_scopes(f"{COMPONENT}:read"))]
CanAdmin = Annotated[Principal, Depends(require_scopes(f"{COMPONENT}:admin"))]
SessionDep = Annotated[Session, Depends(get_session)]


def get_bus(request: Request) -> EventBus:
    return request.app.state.bus


BusDep = Annotated[EventBus, Depends(get_bus)]

EVENT = f"com.necsora.{COMPONENT}"
ORGANIZATION_CREATED = f"{EVENT}.organization.created"
USER_CREATED = f"{EVENT}.user.created"
USER_DEACTIVATED = f"{EVENT}.user.deactivated"
AGENT_CLIENT_REGISTERED = f"{EVENT}.agent-client.registered"
AGENT_CLIENT_REVOKED = f"{EVENT}.agent-client.revoked"

SLUG = r"^[a-z][a-z0-9]*(-[a-z0-9]+)*$"
SCOPE_PATTERN = r"^[a-z][a-z0-9-]*:[a-z][a-z0-9-]*$"
EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
Scope = Annotated[str, StringConstraints(pattern=SCOPE_PATTERN, max_length=100)]
Email = Annotated[
    str,
    StringConstraints(strip_whitespace=True, to_lower=True, max_length=320, pattern=EMAIL_PATTERN),
]
Role = Literal["owner", "admin", "member", "viewer"]
Id = Annotated[str, Field(min_length=26, max_length=26)]
OrganizationId = Id


class CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True)


# ---- Organizations ------------------------------------------------------------------------


class OrganizationCreate(CamelModel):
    slug: str = Field(min_length=2, max_length=64, pattern=SLUG)
    name: str = Field(min_length=1, max_length=200)


class OrganizationOut(CamelModel):
    id: str
    slug: str
    name: str
    status: Literal["active", "suspended"]
    created_at: datetime


class OrganizationPage(CamelModel):
    items: list[OrganizationOut]
    next_cursor: str | None = None


# ---- Users --------------------------------------------------------------------------------


class UserCreate(CamelModel):
    email: Email
    display_name: str = Field(min_length=1, max_length=200)
    external_subject: str | None = Field(
        default=None,
        min_length=1,
        max_length=200,
        description="The `sub` the external identity provider gives this person",
    )


class UserUpdate(CamelModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=200)
    external_subject: str | None = Field(default=None, min_length=1, max_length=200)


class UserOut(CamelModel):
    id: str
    email: str
    display_name: str
    external_subject: str | None
    status: Literal["active", "deactivated"]
    created_at: datetime
    deactivated_at: datetime | None


class UserPage(CamelModel):
    items: list[UserOut]
    next_cursor: str | None = None


# ---- Members ------------------------------------------------------------------------------


class MemberRole(CamelModel):
    role: Role


class MemberOut(CamelModel):
    organization_id: str
    user_id: str
    role: Role
    email: str
    display_name: str
    created_at: datetime


class MemberList(CamelModel):
    items: list[MemberOut]


# ---- Agent clients ------------------------------------------------------------------------


class AgentClientCreate(CamelModel):
    organization_id: str = Field(min_length=26, max_length=26)
    owner_user_id: str = Field(
        min_length=26, max_length=26, description="The person accountable for this agent"
    )
    name: str = Field(min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=1000)
    scopes: list[Scope] = Field(
        min_length=1, max_length=20, json_schema_extra={"uniqueItems": True}
    )

    @field_validator("scopes")
    @classmethod
    def _scopes(cls, value: list[str]) -> list[str]:
        if len(set(value)) != len(value):
            raise ValueError("scopes must be unique")
        return sorted(value)


class AgentClientOut(CamelModel):
    id: str
    organization_id: str
    owner_user_id: str
    name: str
    description: str | None
    scopes: list[str]
    status: Literal["active", "revoked"]
    created_at: datetime
    revoked_at: datetime | None


class AgentClientPage(CamelModel):
    items: list[AgentClientOut]
    next_cursor: str | None = None


# ---- Helpers ------------------------------------------------------------------------------


def _now() -> datetime:
    return datetime.now(UTC)


def _organization(session: Session, organization_id: str) -> Organization:
    organization = session.get(Organization, organization_id)
    if organization is None:
        raise NotFound(f"Organization {organization_id} does not exist")
    return organization


def _user(session: Session, user_id: str) -> User:
    user = session.get(User, user_id)
    if user is None:
        raise NotFound(f"User {user_id} does not exist")
    return user


def _client(session: Session, client_id: str) -> AgentClient:
    client = session.get(AgentClient, client_id)
    if client is None:
        raise NotFound(f"Agent client {client_id} does not exist")
    return client


def _membership(session: Session, organization_id: str, user_id: str) -> Membership | None:
    return session.scalar(
        select(Membership).where(
            Membership.organization_id == organization_id, Membership.user_id == user_id
        )
    )


def _page(session: Session, query, limit: int, cursor: str | None, column):
    query = query.order_by(column)
    if cursor:
        query = query.where(column > cursor)
    rows = list(session.scalars(query.limit(limit + 1)))
    page, more = rows[:limit], len(rows) > limit
    return page, (page[-1].id if more and page else None)


def _taken(session: Session, column, value, what: str) -> None:
    if session.scalar(select(column).where(column == value)) is not None:
        raise Conflict(f"{what} is already in use")


Limit = Annotated[int, Query(ge=1, le=200)]
Cursor = Annotated[str | None, Query(max_length=26)]


# ---- Organizations ------------------------------------------------------------------------


@router.post(
    "/organizations",
    status_code=201,
    response_model=OrganizationOut,
    operation_id="createOrganization",
    summary="Create an organization",
    tags=["organizations"],
)
def create_organization(
    body: OrganizationCreate, principal: CanAdmin, session: SessionDep, bus: BusDep
) -> Organization:
    """Requires scope `necsora-identity:admin`. The slug is unique."""
    _taken(session, Organization.slug, body.slug, f"Slug '{body.slug}'")
    organization = Organization(
        id=new_ulid(), slug=body.slug, name=body.name, status="active", created_at=_now()
    )
    session.add(organization)
    bus.publish(
        session,
        ORGANIZATION_CREATED,
        {"organizationId": organization.id, "slug": organization.slug, "name": organization.name},
        subject=organization.id,
    )
    session.commit()
    logger.info("Organization created", extra={"organizationId": organization.id})
    return organization


@router.get(
    "/organizations",
    response_model=OrganizationPage,
    operation_id="listOrganizations",
    summary="List organizations",
    tags=["organizations"],
)
def list_organizations(
    principal: CanRead, session: SessionDep, limit: Limit = 50, cursor: Cursor = None
) -> OrganizationPage:
    """Requires scope `necsora-identity:read`. Sorted by id (creation order)."""
    rows, next_cursor = _page(session, select(Organization), limit, cursor, Organization.id)
    return OrganizationPage(
        items=[OrganizationOut.model_validate(r) for r in rows], next_cursor=next_cursor
    )


@router.get(
    "/organizations/{organization_id}",
    response_model=OrganizationOut,
    operation_id="getOrganization",
    summary="Get an organization",
    tags=["organizations"],
)
def get_organization(
    organization_id: OrganizationId, principal: CanRead, session: SessionDep
) -> Organization:
    return _organization(session, organization_id)


# ---- Users --------------------------------------------------------------------------------


@router.post(
    "/users",
    status_code=201,
    response_model=UserOut,
    operation_id="createUser",
    summary="Create a user",
    tags=["users"],
)
def create_user(body: UserCreate, principal: CanAdmin, session: SessionDep, bus: BusDep) -> User:
    """Requires scope `necsora-identity:admin`. Email and external subject are unique."""
    _taken(session, User.email, body.email, f"Email '{body.email}'")
    if body.external_subject:
        _taken(session, User.external_subject, body.external_subject, "External subject")
    user = User(
        id=new_ulid(),
        email=body.email,
        display_name=body.display_name,
        external_subject=body.external_subject,
        status="active",
        created_at=_now(),
    )
    session.add(user)
    bus.publish(
        session,
        USER_CREATED,
        {"userId": user.id, "email": user.email, "displayName": user.display_name},
        subject=user.id,
    )
    session.commit()
    logger.info("User created", extra={"userId": user.id})
    return user


@router.get(
    "/users",
    response_model=UserPage,
    operation_id="listUsers",
    summary="List or find users",
    tags=["users"],
)
def list_users(
    principal: CanRead,
    session: SessionDep,
    email: Annotated[str | None, Query(max_length=320)] = None,
    external_subject: Annotated[
        str | None,
        Query(
            alias="externalSubject",
            max_length=200,
            description="Find the person behind an identity-provider `sub`",
        ),
    ] = None,
    organization_id: Annotated[
        str | None,
        Query(
            alias="organizationId", max_length=26, description="Only members of this organization"
        ),
    ] = None,
    limit: Limit = 50,
    cursor: Cursor = None,
) -> UserPage:
    """Requires scope `necsora-identity:read`. Filters combine with AND."""
    query = select(User)
    if email:
        query = query.where(User.email == email.strip().lower())
    if external_subject:
        query = query.where(User.external_subject == external_subject)
    if organization_id:
        query = query.where(
            User.id.in_(
                select(Membership.user_id).where(Membership.organization_id == organization_id)
            )
        )
    rows, next_cursor = _page(session, query, limit, cursor, User.id)
    return UserPage(items=[UserOut.model_validate(r) for r in rows], next_cursor=next_cursor)


@router.get(
    "/users/{user_id}",
    response_model=UserOut,
    operation_id="getUser",
    summary="Get a user",
    tags=["users"],
)
def get_user(user_id: Id, principal: CanRead, session: SessionDep) -> User:
    return _user(session, user_id)


@router.patch(
    "/users/{user_id}",
    response_model=UserOut,
    operation_id="updateUser",
    summary="Update a user's name or external subject",
    tags=["users"],
)
def update_user(user_id: Id, body: UserUpdate, principal: CanAdmin, session: SessionDep) -> User:
    user = _user(session, user_id)
    if body.display_name is not None:
        user.display_name = body.display_name
    if body.external_subject is not None and body.external_subject != user.external_subject:
        _taken(session, User.external_subject, body.external_subject, "External subject")
        user.external_subject = body.external_subject
    session.commit()
    return user


@router.post(
    "/users/{user_id}/deactivation",
    response_model=UserOut,
    operation_id="deactivateUser",
    summary="Deactivate a user",
    tags=["users"],
)
def deactivate_user(user_id: Id, principal: CanAdmin, session: SessionDep, bus: BusDep) -> User:
    """Requires scope `necsora-identity:admin`. Also revokes the agents the person owns, so
    nothing keeps acting for someone who is no longer here. Safe to repeat."""
    user = _user(session, user_id)
    if user.status == "deactivated":
        return user
    now = _now()
    user.status, user.deactivated_at = "deactivated", now
    for client in session.scalars(
        select(AgentClient).where(
            AgentClient.owner_user_id == user.id, AgentClient.status == "active"
        )
    ):
        _revoke(session, bus, client, now, reason="owner-deactivated")
    bus.publish(
        session, USER_DEACTIVATED, {"userId": user.id, "email": user.email}, subject=user.id
    )
    session.commit()
    logger.info("User deactivated", extra={"userId": user.id})
    return user


# ---- Members ------------------------------------------------------------------------------


def _member_out(membership: Membership, user: User) -> MemberOut:
    return MemberOut(
        organization_id=membership.organization_id,
        user_id=user.id,
        role=membership.role,
        email=user.email,
        display_name=user.display_name,
        created_at=membership.created_at,
    )


@router.get(
    "/organizations/{organization_id}/members",
    response_model=MemberList,
    operation_id="listMembers",
    summary="List the members of an organization",
    tags=["members"],
)
def list_members(
    organization_id: OrganizationId, principal: CanRead, session: SessionDep
) -> MemberList:
    _organization(session, organization_id)
    rows = session.execute(
        select(Membership, User)
        .join(User, User.id == Membership.user_id)
        .where(Membership.organization_id == organization_id)
        .order_by(Membership.id)
    )
    return MemberList(items=[_member_out(m, u) for m, u in rows])


@router.put(
    "/organizations/{organization_id}/members/{user_id}",
    response_model=MemberOut,
    operation_id="setMemberRole",
    summary="Add a user to an organization, or change their role",
    tags=["members"],
)
def set_member_role(
    organization_id: OrganizationId,
    user_id: Id,
    body: MemberRole,
    principal: CanAdmin,
    session: SessionDep,
) -> MemberOut:
    """Requires scope `necsora-identity:admin`. The last owner cannot be demoted."""
    organization = _organization(session, organization_id)
    user = _user(session, user_id)
    if organization.status != "active":
        raise Conflict("The organization is suspended")
    if user.status != "active":
        raise Conflict("The user is deactivated")
    membership = _membership(session, organization.id, user.id)
    if membership is None:
        membership = Membership(
            id=new_ulid(),
            organization_id=organization.id,
            user_id=user.id,
            role=body.role,
            created_at=_now(),
        )
        session.add(membership)
    elif membership.role == "owner" and body.role != "owner":
        _require_another_owner(session, organization.id, user.id)
    membership.role = body.role
    session.commit()
    return _member_out(membership, user)


@router.delete(
    "/organizations/{organization_id}/members/{user_id}",
    status_code=204,
    operation_id="removeMember",
    summary="Remove a user from an organization",
    tags=["members"],
)
def remove_member(
    organization_id: OrganizationId,
    user_id: Id,
    principal: CanAdmin,
    session: SessionDep,
    bus: BusDep,
) -> Response:
    """Requires scope `necsora-identity:admin`. The last owner cannot be removed, and the
    person's agents in that organization are revoked."""
    membership = _membership(session, organization_id, user_id)
    if membership is None:
        raise NotFound("The user is not a member of the organization")
    if membership.role == "owner":
        _require_another_owner(session, organization_id, user_id)
    now = _now()
    for client in session.scalars(
        select(AgentClient).where(
            AgentClient.organization_id == organization_id,
            AgentClient.owner_user_id == user_id,
            AgentClient.status == "active",
        )
    ):
        _revoke(session, bus, client, now, reason="owner-removed")
    session.delete(membership)
    session.commit()
    return Response(status_code=204)


def _require_another_owner(session: Session, organization_id: str, user_id: str) -> None:
    other = session.scalar(
        select(Membership.id).where(
            Membership.organization_id == organization_id,
            Membership.role == "owner",
            Membership.user_id != user_id,
        )
    )
    if other is None:
        raise Conflict("An organization must keep at least one owner")


# ---- Agent clients ------------------------------------------------------------------------


def _revoke(
    session: Session, bus: EventBus, client: AgentClient, now: datetime, *, reason: str
) -> None:
    client.status, client.revoked_at = "revoked", now
    bus.publish(
        session,
        AGENT_CLIENT_REVOKED,
        {"agentClientId": client.id, "organizationId": client.organization_id, "reason": reason},
        subject=client.id,
    )


@router.post(
    "/agent-clients",
    status_code=201,
    response_model=AgentClientOut,
    operation_id="registerAgentClient",
    summary="Register an agent that acts in an organization",
    tags=["agent-clients"],
)
def register_agent_client(
    body: AgentClientCreate, principal: CanAdmin, session: SessionDep, bus: BusDep
) -> AgentClient:
    """Requires scope `necsora-identity:admin`. The owner must be an active member of the
    organization; the agent can never hold more than the scopes listed here. The agent's
    credentials come from the identity provider, not from this component."""
    organization = _organization(session, body.organization_id)
    owner = _user(session, body.owner_user_id)
    if organization.status != "active":
        raise Conflict("The organization is suspended")
    if owner.status != "active" or _membership(session, organization.id, owner.id) is None:
        raise Conflict("The owner must be an active member of the organization")
    if session.scalar(
        select(AgentClient.id).where(
            AgentClient.organization_id == organization.id, AgentClient.name == body.name
        )
    ):
        raise Conflict(f"The organization already has an agent named '{body.name}'")
    client = AgentClient(
        id=new_ulid(),
        organization_id=organization.id,
        owner_user_id=owner.id,
        name=body.name,
        description=body.description,
        scopes=body.scopes,
        status="active",
        created_at=_now(),
    )
    session.add(client)
    bus.publish(
        session,
        AGENT_CLIENT_REGISTERED,
        {
            "agentClientId": client.id,
            "organizationId": organization.id,
            "ownerUserId": owner.id,
            "name": client.name,
            "scopes": client.scopes,
        },
        subject=client.id,
    )
    session.commit()
    logger.info("Agent client registered", extra={"agentClientId": client.id})
    return client


@router.get(
    "/agent-clients",
    response_model=AgentClientPage,
    operation_id="listAgentClients",
    summary="List agents",
    tags=["agent-clients"],
)
def list_agent_clients(
    principal: CanRead,
    session: SessionDep,
    organization_id: Annotated[str | None, Query(alias="organizationId", max_length=26)] = None,
    owner_user_id: Annotated[str | None, Query(alias="ownerUserId", max_length=26)] = None,
    status: Literal["active", "revoked"] | None = None,
    limit: Limit = 50,
    cursor: Cursor = None,
) -> AgentClientPage:
    """Requires scope `necsora-identity:read`. Filters combine with AND."""
    query = select(AgentClient)
    if organization_id:
        query = query.where(AgentClient.organization_id == organization_id)
    if owner_user_id:
        query = query.where(AgentClient.owner_user_id == owner_user_id)
    if status:
        query = query.where(AgentClient.status == status)
    rows, next_cursor = _page(session, query, limit, cursor, AgentClient.id)
    return AgentClientPage(
        items=[AgentClientOut.model_validate(r) for r in rows], next_cursor=next_cursor
    )


@router.get(
    "/agent-clients/{agent_client_id}",
    response_model=AgentClientOut,
    operation_id="getAgentClient",
    summary="Get an agent",
    tags=["agent-clients"],
)
def get_agent_client(agent_client_id: Id, principal: CanRead, session: SessionDep) -> AgentClient:
    return _client(session, agent_client_id)


@router.post(
    "/agent-clients/{agent_client_id}/revocation",
    response_model=AgentClientOut,
    operation_id="revokeAgentClient",
    summary="Revoke an agent",
    tags=["agent-clients"],
)
def revoke_agent_client(
    agent_client_id: Id, principal: CanAdmin, session: SessionDep, bus: BusDep
) -> AgentClient:
    """Requires scope `necsora-identity:admin`. Safe to repeat."""
    client = _client(session, agent_client_id)
    if client.status == "active":
        _revoke(session, bus, client, _now(), reason="revoked")
        session.commit()
    return client
