"""Keeps the accounts of Clerk aligned with the users and roles of this component.

Off unless ``NECSORA_IDENTITY_CLERK_SECRET_KEY`` is set. It reacts to identity's own events and
always writes what is stored now, so a late or repeated event does no harm.

A tenant role of the user's own, named after one of the allowed scopes and assigned to them
directly, gives that scope to their Clerk account. Roles of modules, or held through a group or a
profile, give none. A Clerk account belongs to the customer, so a role of any application tenant
counts.

A handler that raises is retried by the broker a few times: a longer outage of Clerk loses the
change (see the log)."""

import logging
from typing import Any

from necsora_core.events import EventBus
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import COMPONENT
from .clerk import Clerk
from .models import Role, RoleAssignment, User

logger = logging.getLogger(__name__)

EVENT = f"com.necsora.{COMPONENT}"
# Needed to sign in: it goes with any other scope, which would otherwise replace the default
BASE_SCOPE = f"{COMPONENT}:read"
# For modules only, never for people: not even the configuration can give it
NEVER = f"{COMPONENT}:setup"


def scopes_of(session: Session, customer_id: str, email: str, allowed: list[str]) -> list[str]:
    """What the roles of this person give, in the order of ``allowed``."""
    query = (
        select(Role.name)
        .join(RoleAssignment, RoleAssignment.id_roles == Role.id_roles)
        .join(User, User.id == RoleAssignment.subject_id)
        .where(Role.customer_id == customer_id, User.customer_id == customer_id)
        .where(User.email == email, Role.module == "")
    )
    held = set(session.scalars(query))
    return [scope for scope in allowed if scope in held and scope != NEVER]


def register(bus: EventBus, clerk: Clerk, customer: str, allowed: list[str]) -> None:
    def user(session: Session, user_id: str) -> User | None:
        query = select(User).where(User.id == user_id, User.customer_id == customer)
        return session.scalar(query)

    def align(session: Session, user_ids: list[str]) -> None:
        if not allowed:
            return
        for user_id in user_ids:
            if found := user(session, user_id):
                scopes = scopes_of(session, customer, found.email, allowed)
                clerk.set_role_scopes(found.email, scopes, BASE_SCOPE)

    def on(type_: str):
        def decorate(handler):
            def ours(session: Session, event: dict[str, Any]) -> None:
                if event.get("customerid") == customer:
                    handler(session, event["data"])

            # the name of the function is the name of the durable consumer
            ours.__name__ = f"clerk_{handler.__name__}"
            bus.handler(f"{EVENT}.{type_}")(ours)
            return handler

        return decorate

    @on("user.created")
    def create_account(session: Session, data: dict[str, Any]) -> None:
        found = user(session, data["userId"])
        if found is None or found.status != "active":
            return  # deactivated meanwhile: no account for them
        clerk.create_user(found.email, found.display_name)
        align(session, [found.id])  # roles may have been assigned before the account existed

    @on("user.deactivated")
    def ban_account(session: Session, data: dict[str, Any]) -> None:
        found = user(session, data["userId"])
        if found is not None and found.status == "active":
            return  # reactivated meanwhile
        clerk.ban_user(data["email"])

    @on("user.reactivated")
    def unban_account(session: Session, data: dict[str, Any]) -> None:
        found = user(session, data["userId"])
        if found is None or found.status != "active":
            return  # deactivated again meanwhile
        # one account for all the application tenants: it stays banned while any has them off
        elsewhere = select(User.id).where(
            User.customer_id == customer,
            User.email == found.email,
            User.status == "deactivated",
        )
        if session.scalar(elsewhere.limit(1)) is not None:
            return
        clerk.create_user(found.email, found.display_name)  # none if off before it was made
        clerk.unban_user(found.email)
        align(session, [found.id])

    @on("role.updated")
    def rename_role(session: Session, data: dict[str, Any]) -> None:
        query = (
            select(RoleAssignment.subject_id)
            .join(Role, Role.id_roles == RoleAssignment.id_roles)
            .where(Role.id == data["roleId"], Role.customer_id == customer)
        )
        align(session, list(session.scalars(query)))

    @on("role.deleted")
    def delete_role(session: Session, data: dict[str, Any]) -> None:
        align(session, data.get("userIds", []))

    @on("role.assigned")
    def give_role(session: Session, data: dict[str, Any]) -> None:
        if data["subjectType"] == "user":
            align(session, [data["subjectId"]])

    @on("role.unassigned")
    def take_role(session: Session, data: dict[str, Any]) -> None:
        if data["subjectType"] == "user":
            align(session, [data["subjectId"]])
