"""Dependencies and helpers shared by the routers."""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, Query, Request
from necsora_core import Principal, Tenant, require_scopes
from necsora_core.events import EventBus
from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel
from sqlalchemy.orm import Session

from .. import COMPONENT
from ..db import get_session

CanRead = Annotated[Principal, Depends(require_scopes(f"{COMPONENT}:read", customer=True))]
CanAdmin = Annotated[Principal, Depends(require_scopes(f"{COMPONENT}:admin", customer=True))]
SessionDep = Annotated[Session, Depends(get_session)]


def get_bus(request: Request) -> EventBus:
    return request.app.state.bus


BusDep = Annotated[EventBus, Depends(get_bus)]

EVENT = f"com.necsora.{COMPONENT}"
Id = Annotated[str, Field(min_length=26, max_length=26)]
Limit = Annotated[int, Query(ge=1, le=200)]
Cursor = Annotated[str | None, Query(max_length=26)]


class CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True)


def now() -> datetime:
    return datetime.now(UTC)


def in_tenant(model, tenant: Tenant):
    return (model.customer_id == tenant.customer_id) & (model.tenant_id == tenant.id)


def paginate(session: Session, query, limit: int, cursor: str | None, column):
    """One page ordered by ``column``; the next cursor is its value in the last row."""
    query = query.order_by(column)
    if cursor:
        query = query.where(column > cursor)
    rows = list(session.scalars(query.limit(limit + 1)))
    page, more = rows[:limit], len(rows) > limit
    return page, (getattr(page[-1], column.key) if more and page else None)
