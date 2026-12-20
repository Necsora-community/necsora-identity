"""Users, roles and agent clients, per application tenant.

Every operation lives under ``/v1/tenants/{tenantId}``. The customer tenant comes from the
token (``tid``) and the application tenant from the path; data is always keyed by both, so the
same ``tenantId`` under two customers is two unrelated tenants. A tenant exists as soon as
something is stored under it: there is nothing to create first.

This component does not issue tokens: sign-in and token issuing belong to an external identity
provider, whose ``sub`` is stored in ``externalSubject`` so other components can resolve a
token to a person.
"""

import logging
from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Request
from necsora_core import (
    Conflict,
    NotFound,
    Principal,
    Tenant,
    TenantDep,
    new_ulid,
    require_scopes,
)
from necsora_core.events import EventBus
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator
from pydantic.alias_generators import to_camel
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import COMPONENT
from ..db import get_session
from ..models import AgentClient, User

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/tenants/{tenantId}")

CanRead = Annotated[Principal, Depends(require_scopes(f"{COMPONENT}:read", customer=True))]
CanAdmin = Annotated[Principal, Depends(require_scopes(f"{COMPONENT}:admin", customer=True))]
SessionDep = Annotated[Session, Depends(get_session)]


def get_bus(request: Request) -> EventBus:
    return request.app.state.bus


BusDep = Annotated[EventBus, Depends(get_bus)]

EVENT = f"com.necsora.{COMPONENT}"
USER_CREATED = f"{EVENT}.user.created"
USER_DEACTIVATED = f"{EVENT}.user.deactivated"
AGENT_CLIENT_REGISTERED = f"{EVENT}.agent-client.registered"
AGENT_CLIENT_REVOKED = f"{EVENT}.agent-client.revoked"

SCOPE_PATTERN = r"^[a-z][a-z0-9-]*:[a-z][a-z0-9-]*$"
# Explicit characters, not \s: Python and JSON Schema disagree on which ones are whitespace.
EMAIL_PATTERN = r"^[^@ \t\r\n]+@[^@ \t\r\n]+\.[^@ \t\r\n]+$"
Scope = Annotated[str, StringConstraints(pattern=SCOPE_PATTERN, max_length=100)]
Email = Annotated[
    str,
    StringConstraints(to_lower=True, max_length=320, pattern=EMAIL_PATTERN),
]
Role = Literal["owner", "admin", "member", "viewer"]
Id = Annotated[str, Field(min_length=26, max_length=26)]


class CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True)


# ---- Users --------------------------------------------------------------------------------


class UserCreate(CamelModel):
    email: Email
    display_name: str = Field(min_length=1, max_length=200)
    role: Role = "member"
    external_subject: str | None = Field(
        default=None,
        min_length=1,
        max_length=200,
        description="The `sub` the external identity provider gives this person",
    )


class UserUpdate(CamelModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=200)
    role: Role | None = None
    external_subject: str | None = Field(default=None, min_length=1, max_length=200)


class UserOut(CamelModel):
    id: str
    email: str
    display_name: str
    role: Role
    external_subject: str | None
    status: Literal["active", "deactivated"]
    created_at: datetime
    deactivated_at: datetime | None


class UserPage(CamelModel):
    items: list[UserOut]
    next_cursor: str | None = None


# ---- Agent clients ------------------------------------------------------------------------


class AgentClientCreate(CamelModel):
    owner_user_id: Id = Field(description="The person accountable for this agent")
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


def _user(session: Session, tenant: Tenant, user_id: str) -> User:
    user = session.get(User, user_id)
    if user is None or (user.customer_id, user.tenant_id) != tenant.key:
        raise NotFound(f"User {user_id} does not exist")
    return user


def _client(session: Session, tenant: Tenant, client_id: str) -> AgentClient:
    client = session.get(AgentClient, client_id)
    if client is None or (client.customer_id, client.tenant_id) != tenant.key:
        raise NotFound(f"Agent client {client_id} does not exist")
    return client


def _page(session: Session, query, limit: int, cursor: str | None, column):
    query = query.order_by(column)
    if cursor:
        query = query.where(column > cursor)
    rows = list(session.scalars(query.limit(limit + 1)))
    page, more = rows[:limit], len(rows) > limit
    return page, (page[-1].id if more and page else None)


def _in_tenant(model, tenant: Tenant):
    return (model.customer_id == tenant.customer_id) & (model.tenant_id == tenant.id)


def _require_unique(session: Session, tenant: Tenant, *, email=None, subject=None, skip=None):
    if email is not None:
        found = session.scalar(select(User.id).where(_in_tenant(User, tenant), User.email == email))
        if found and found != skip:
            raise Conflict(f"Email '{email}' is already used in this tenant")
    if subject is not None:
        found = session.scalar(
            select(User.id).where(_in_tenant(User, tenant), User.external_subject == subject)
        )
        if found and found != skip:
            raise Conflict("That external subject is already used in this tenant")


def _other_active_owner(session: Session, tenant: Tenant, user_id: str) -> bool:
    return (
        session.scalar(
            select(User.id).where(
                _in_tenant(User, tenant),
                User.role == "owner",
                User.status == "active",
                User.id != user_id,
            )
        )
        is not None
    )


Limit = Annotated[int, Query(ge=1, le=200)]
Cursor = Annotated[str | None, Query(max_length=26)]


# ---- Users --------------------------------------------------------------------------------


@router.post(
    "/users",
    status_code=201,
    response_model=UserOut,
    operation_id="createUser",
    summary="Create a user in a tenant",
    tags=["users"],
)
def create_user(
    body: UserCreate, principal: CanAdmin, tenant: TenantDep, session: SessionDep, bus: BusDep
) -> User:
    """Requires scope `necsora-identity:admin`. Email and external subject are unique within
    the tenant; the same person can exist in several tenants."""
    _require_unique(session, tenant, email=body.email, subject=body.external_subject)
    user = User(
        id=new_ulid(),
        customer_id=tenant.customer_id,
        tenant_id=tenant.id,
        email=body.email,
        display_name=body.display_name,
        external_subject=body.external_subject,
        role=body.role,
        status="active",
        created_at=_now(),
    )
    session.add(user)
    bus.publish(
        session,
        USER_CREATED,
        {
            "userId": user.id,
            "email": user.email,
            "displayName": user.display_name,
            "role": user.role,
        },
        subject=user.id,
        customer_id=tenant.customer_id,
        tenant_id=tenant.id,
    )
    session.commit()
    logger.info("User created", extra={"userId": user.id})
    return user


@router.get(
    "/users",
    response_model=UserPage,
    operation_id="listUsers",
    summary="List or find the users of a tenant",
    tags=["users"],
)
def list_users(
    principal: CanRead,
    tenant: TenantDep,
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
    role: Role | None = None,
    status: Literal["active", "deactivated"] | None = None,
    limit: Limit = 50,
    cursor: Cursor = None,
) -> UserPage:
    """Requires scope `necsora-identity:read`. Filters combine with AND."""
    query = select(User).where(_in_tenant(User, tenant))
    if email:
        query = query.where(User.email == email.lower())
    if external_subject:
        query = query.where(User.external_subject == external_subject)
    if role:
        query = query.where(User.role == role)
    if status:
        query = query.where(User.status == status)
    rows, next_cursor = _page(session, query, limit, cursor, User.id)
    return UserPage(items=[UserOut.model_validate(r) for r in rows], next_cursor=next_cursor)


@router.get(
    "/users/{user_id}",
    response_model=UserOut,
    operation_id="getUser",
    summary="Get a user",
    tags=["users"],
)
def get_user(user_id: Id, principal: CanRead, tenant: TenantDep, session: SessionDep) -> User:
    return _user(session, tenant, user_id)


@router.patch(
    "/users/{user_id}",
    response_model=UserOut,
    operation_id="updateUser",
    summary="Update a user's name, role or external subject",
    tags=["users"],
)
def update_user(
    user_id: Id, body: UserUpdate, principal: CanAdmin, tenant: TenantDep, session: SessionDep
) -> User:
    """Requires scope `necsora-identity:admin`. The last active owner cannot be demoted."""
    user = _user(session, tenant, user_id)
    if body.role is not None and body.role != user.role:
        last_owner = user.role == "owner" and user.status == "active"
        if last_owner and not _other_active_owner(session, tenant, user.id):
            raise Conflict("A tenant that has an owner must keep at least one")
        user.role = body.role
    if body.display_name is not None:
        user.display_name = body.display_name
    if body.external_subject is not None and body.external_subject != user.external_subject:
        _require_unique(session, tenant, subject=body.external_subject, skip=user.id)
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
def deactivate_user(
    user_id: Id, principal: CanAdmin, tenant: TenantDep, session: SessionDep, bus: BusDep
) -> User:
    """Requires scope `necsora-identity:admin`. Also revokes the agents the person owns in
    this tenant, so nothing keeps acting for someone who is no longer there. The last active
    owner cannot be deactivated. Safe to repeat."""
    user = _user(session, tenant, user_id)
    if user.status == "deactivated":
        return user
    if user.role == "owner" and not _other_active_owner(session, tenant, user.id):
        raise Conflict("A tenant that has an owner must keep at least one")
    now = _now()
    user.status, user.deactivated_at = "deactivated", now
    for client in session.scalars(
        select(AgentClient).where(
            _in_tenant(AgentClient, tenant),
            AgentClient.owner_user_id == user.id,
            AgentClient.status == "active",
        )
    ):
        _revoke(session, bus, tenant, client, now, reason="owner-deactivated")
    bus.publish(
        session,
        USER_DEACTIVATED,
        {"userId": user.id, "email": user.email},
        subject=user.id,
        customer_id=tenant.customer_id,
        tenant_id=tenant.id,
    )
    session.commit()
    logger.info("User deactivated", extra={"userId": user.id})
    return user


# ---- Agent clients ------------------------------------------------------------------------


def _revoke(
    session: Session,
    bus: EventBus,
    tenant: Tenant,
    client: AgentClient,
    now: datetime,
    *,
    reason: str,
) -> None:
    client.status, client.revoked_at = "revoked", now
    bus.publish(
        session,
        AGENT_CLIENT_REVOKED,
        {"agentClientId": client.id, "reason": reason},
        subject=client.id,
        customer_id=tenant.customer_id,
        tenant_id=tenant.id,
    )


@router.post(
    "/agent-clients",
    status_code=201,
    response_model=AgentClientOut,
    operation_id="registerAgentClient",
    summary="Register an agent that acts in a tenant",
    tags=["agent-clients"],
)
def register_agent_client(
    body: AgentClientCreate,
    principal: CanAdmin,
    tenant: TenantDep,
    session: SessionDep,
    bus: BusDep,
) -> AgentClient:
    """Requires scope `necsora-identity:admin`. The owner must be an active user of the
    tenant; the agent can never hold more than the scopes listed here. The agent's credentials
    come from the identity provider, not from this component."""
    owner = _user(session, tenant, body.owner_user_id)
    if owner.status != "active":
        raise Conflict("The owner must be an active user of the tenant")
    if session.scalar(
        select(AgentClient.id).where(_in_tenant(AgentClient, tenant), AgentClient.name == body.name)
    ):
        raise Conflict(f"The tenant already has an agent named '{body.name}'")
    client = AgentClient(
        id=new_ulid(),
        customer_id=tenant.customer_id,
        tenant_id=tenant.id,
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
            "ownerUserId": owner.id,
            "name": client.name,
            "scopes": client.scopes,
        },
        subject=client.id,
        customer_id=tenant.customer_id,
        tenant_id=tenant.id,
    )
    session.commit()
    logger.info("Agent client registered", extra={"agentClientId": client.id})
    return client


@router.get(
    "/agent-clients",
    response_model=AgentClientPage,
    operation_id="listAgentClients",
    summary="List the agents of a tenant",
    tags=["agent-clients"],
)
def list_agent_clients(
    principal: CanRead,
    tenant: TenantDep,
    session: SessionDep,
    owner_user_id: Annotated[str | None, Query(alias="ownerUserId", max_length=26)] = None,
    status: Literal["active", "revoked"] | None = None,
    limit: Limit = 50,
    cursor: Cursor = None,
) -> AgentClientPage:
    """Requires scope `necsora-identity:read`. Filters combine with AND."""
    query = select(AgentClient).where(_in_tenant(AgentClient, tenant))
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
def get_agent_client(
    agent_client_id: Id, principal: CanRead, tenant: TenantDep, session: SessionDep
) -> AgentClient:
    return _client(session, tenant, agent_client_id)


@router.post(
    "/agent-clients/{agent_client_id}/revocation",
    response_model=AgentClientOut,
    operation_id="revokeAgentClient",
    summary="Revoke an agent",
    tags=["agent-clients"],
)
def revoke_agent_client(
    agent_client_id: Id,
    principal: CanAdmin,
    tenant: TenantDep,
    session: SessionDep,
    bus: BusDep,
) -> AgentClient:
    """Requires scope `necsora-identity:admin`. Safe to repeat."""
    client = _client(session, tenant, agent_client_id)
    if client.status == "active":
        _revoke(session, bus, tenant, client, _now(), reason="revoked")
        session.commit()
    return client
