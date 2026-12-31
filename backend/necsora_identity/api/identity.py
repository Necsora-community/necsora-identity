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
import re
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Query
from necsora_core import Conflict, NotFound, Principal, Problem, Tenant, TenantDep, new_ulid
from necsora_core.events import EventBus
from pydantic import Field, StringConstraints, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import default_menu
from ..groups import add_member, remove_from_all_groups
from ..models import AgentClient, Group, User
from ..modules import module_groups, set_up_groups
from ..permissions import unassign_all
from .common import (
    COMPONENT,
    EVENT,
    BusDep,
    CamelModel,
    CanAdmin,
    CanRead,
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

USER_CREATED = f"{EVENT}.user.created"
USER_DEACTIVATED = f"{EVENT}.user.deactivated"
USER_REACTIVATED = f"{EVENT}.user.reactivated"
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


def _user(session: Session, tenant: Tenant, user_id: str, *, lock: bool = False) -> User:
    query = select(User).where(User.id == user_id)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    user = session.scalar(query)
    if user is None or (user.customer_id, user.tenant_id) != tenant.key:
        raise NotFound(f"User {user_id} does not exist")
    return user


def _client(session: Session, tenant: Tenant, client_id: str, *, lock: bool = False) -> AgentClient:
    query = select(AgentClient).where(AgentClient.id == client_id)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    client = session.scalar(query)
    if client is None or (client.customer_id, client.tenant_id) != tenant.key:
        raise NotFound(f"Agent client {client_id} does not exist")
    return client


def _require_unique(session: Session, tenant: Tenant, *, email=None, subject=None, skip=None):
    if email is not None:
        found = session.scalar(select(User.id).where(in_tenant(User, tenant), User.email == email))
        if found and found != skip:
            raise Conflict(f"Email '{email}' is already used in this tenant")
    if subject is not None:
        found = session.scalar(
            select(User.id).where(in_tenant(User, tenant), User.external_subject == subject)
        )
        if found and found != skip:
            raise Conflict("That external subject is already used in this tenant")


def _verified_email(principal: Principal) -> str:
    """The token's email, only if the identity provider says it verified it."""
    email = str(principal.claims.get("email") or "").strip().lower()
    verified = principal.claims.get("email_verified") in (True, "true")
    if not verified or len(email) > 320 or not re.match(EMAIL_PATTERN, email):
        raise Conflict("The token carries no verified email")
    return email


def _add_user(
    session: Session,
    bus: EventBus,
    tenant: Tenant,
    email: str,
    display_name: str,
    external_subject: str | None,
) -> User:
    """A new active user, in the group `users` when the tenant has it. Nothing is committed
    here."""
    user = User(
        id=new_ulid(),
        customer_id=tenant.customer_id,
        tenant_id=tenant.id,
        email=email,
        display_name=display_name,
        external_subject=external_subject,
        status="active",
        created_at=now(),
    )
    session.add(user)
    bus.publish(
        session,
        USER_CREATED,
        {"userId": user.id, "email": user.email, "displayName": user.display_name},
        subject=user.id,
        customer_id=tenant.customer_id,
        tenant_id=tenant.id,
    )
    session.flush()
    if users := _users_group(session, tenant):
        add_member(session, bus, tenant, users, user.id)
    return user


def _users_group(session: Session, tenant: Tenant) -> Group | None:
    return next(
        (g for g in module_groups(session, tenant, COMPONENT) if g.name_key == "users"), None
    )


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
    the tenant; the same person can exist in several tenants. The new user joins the group
    `users`, when the tenant has it."""
    _require_unique(session, tenant, email=body.email, subject=body.external_subject)
    user = _add_user(session, bus, tenant, body.email, body.display_name, body.external_subject)
    session.commit()
    logger.info("User created", extra={"userId": user.id})
    return user


@router.put(
    "/me",
    response_model=UserOut,
    operation_id="registerCurrentUser",
    summary="Register the signed-in person as a user of the tenant",
    tags=["users"],
)
def register_current_user(
    principal: CanRead, tenant: TenantDep, session: SessionDep, bus: BusDep
) -> User:
    """Requires scope `necsora-identity:read`, and a token of the person (not of an agent) with
    the claims `email`, `email_verified` and optionally `name`. Safe to repeat.

    The user whose external subject is the token's `sub` is returned as it is, even when
    deactivated. Otherwise the user with that email, if not linked yet, is linked to the `sub`.
    Otherwise a user is created. Either way the person joins the group `users`; the default
    groups `admin` and `users` and the default menu are created if the tenant has none."""
    if principal.actor is not None:
        raise Problem(403, "forbidden", "Not allowed", "Only a person can register themselves")
    subject = principal.subject
    for attempt in range(2):
        user = session.scalar(
            select(User).where(in_tenant(User, tenant), User.external_subject == subject)
        )
        if user is not None:
            return user
        email = _verified_email(principal)
        user = session.scalar(select(User).where(in_tenant(User, tenant), User.email == email))
        try:
            if _users_group(session, tenant) is None:
                set_up_groups(session, bus, tenant, COMPONENT, [])  # admin and users
                default_menu.set_up(session, bus, tenant)
            if user is None:
                name = str(principal.claims.get("name") or "").strip() or email
                user = _add_user(session, bus, tenant, email, name[:200], subject)
            elif user.external_subject is None:
                if user.status == "active":
                    user.external_subject = subject
                    add_member(session, bus, tenant, _users_group(session, tenant), user.id)
            else:
                raise Conflict("That email belongs to a user linked to another account")
            session.commit()
            return user
        except IntegrityError:  # another request of the same person got there first
            session.rollback()
            if attempt:
                raise
    raise AssertionError("unreachable")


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
    status: Literal["active", "deactivated"] | None = None,
    limit: Limit = 50,
    cursor: Cursor = None,
) -> UserPage:
    """Requires scope `necsora-identity:read`. Filters combine with AND."""
    query = select(User).where(in_tenant(User, tenant))
    if email:
        query = query.where(User.email == email.lower())
    if external_subject:
        query = query.where(User.external_subject == external_subject)
    if status:
        query = query.where(User.status == status)
    rows, next_cursor = paginate(session, query, limit, cursor, User.id)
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
    summary="Update a user's name or external subject",
    tags=["users"],
)
def update_user(
    user_id: Id, body: UserUpdate, principal: CanAdmin, tenant: TenantDep, session: SessionDep
) -> User:
    """Requires scope `necsora-identity:admin`."""
    user = _user(session, tenant, user_id)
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
    this tenant, so nothing keeps acting for someone who is no longer there. The person and
    their agents leave every group and lose every role. Safe to repeat."""
    user = _user(session, tenant, user_id, lock=True)
    if user.status == "deactivated":
        return user
    at = now()
    user.status, user.deactivated_at = "deactivated", at
    for client in session.scalars(
        select(AgentClient).where(
            in_tenant(AgentClient, tenant),
            AgentClient.id_users == user.id_users,
            AgentClient.status == "active",
        )
    ):
        _revoke(session, bus, tenant, client, at, reason="owner-deactivated")
    remove_from_all_groups(session, bus, tenant, user.id)
    unassign_all(session, bus, tenant, user.id)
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


@router.post(
    "/users/{user_id}/reactivation",
    response_model=UserOut,
    operation_id="reactivateUser",
    summary="Reactivate a deactivated user",
    tags=["users"],
)
def reactivate_user(
    user_id: Id, principal: CanAdmin, tenant: TenantDep, session: SessionDep, bus: BusDep
) -> User:
    """Requires scope `necsora-identity:admin`. The person joins the group `users`, when the
    tenant has it, like a new user. The other groups, roles and profiles they had are not
    given back, and the agents revoked by the deactivation stay revoked. Safe to repeat."""
    user = _user(session, tenant, user_id, lock=True)
    if user.status == "active":
        return user
    user.status, user.deactivated_at = "active", None
    bus.publish(
        session,
        USER_REACTIVATED,
        {"userId": user.id, "email": user.email},
        subject=user.id,
        customer_id=tenant.customer_id,
        tenant_id=tenant.id,
    )
    session.flush()
    if users := _users_group(session, tenant):
        add_member(session, bus, tenant, users, user.id)
    session.commit()
    logger.info("User reactivated", extra={"userId": user.id})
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
    remove_from_all_groups(session, bus, tenant, client.id)
    unassign_all(session, bus, tenant, client.id)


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
        select(AgentClient.id).where(in_tenant(AgentClient, tenant), AgentClient.name == body.name)
    ):
        raise Conflict(f"The tenant already has an agent named '{body.name}'")
    client = AgentClient(
        id=new_ulid(),
        customer_id=tenant.customer_id,
        tenant_id=tenant.id,
        id_users=owner.id_users,
        name=body.name,
        description=body.description,
        scopes=body.scopes,
        status="active",
        created_at=now(),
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
    query = select(AgentClient).where(in_tenant(AgentClient, tenant))
    if owner_user_id:
        query = query.where(AgentClient.owner_user_id == owner_user_id)
    if status:
        query = query.where(AgentClient.status == status)
    rows, next_cursor = paginate(session, query, limit, cursor, AgentClient.id)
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
    """Requires scope `necsora-identity:admin`. The agent leaves every group and loses every
    role. Safe to repeat."""
    client = _client(session, tenant, agent_client_id, lock=True)
    if client.status == "active":
        _revoke(session, bus, tenant, client, now(), reason="revoked")
        session.commit()
    return client
