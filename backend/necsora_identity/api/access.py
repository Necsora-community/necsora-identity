"""Who may read and manage groups and roles of a tenant.

The token scope, as everywhere, or being a member of identity's admin group there: a person
with their own token (not an agent acting for them) whose ``sub`` is the external subject of
an active user of the tenant. Membership counts in that tenant only, and opens nothing else.
"""

from typing import Annotated

from fastapi import Depends
from necsora_core import Forbidden, Principal, Tenant, TenantDep
from necsora_core.auth import get_principal
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import COMPONENT, inheritance
from ..models import Group, User
from .common import SessionDep, in_tenant, now


def _is_admin_member(session: Session, tenant: Tenant, principal: Principal) -> bool:
    if principal.actor is not None:
        return False
    user_id = session.scalar(
        select(User.id).where(
            in_tenant(User, tenant),
            User.external_subject == principal.subject,
            User.status == "active",
        )
    )
    if user_id is None:
        return False
    query = inheritance.valid_groups_of(session, tenant, user_id, now().date()).where(
        Group.module == COMPONENT, Group.name_key == "admin"
    )
    return session.scalar(query) is not None


def _requires(scope: str):
    async def dependency(
        principal: Annotated[Principal, Depends(get_principal)],
        tenant: TenantDep,
        session: SessionDep,
    ) -> Principal:
        if principal.has_scopes([scope]) or _is_admin_member(session, tenant, principal):
            return principal
        raise Forbidden("Missing required scopes", requiredScopes=[scope])

    return dependency


ReadAccess = Annotated[Principal, Depends(_requires(f"{COMPONENT}:read"))]
ManageAccess = Annotated[Principal, Depends(_requires(f"{COMPONENT}:admin"))]
