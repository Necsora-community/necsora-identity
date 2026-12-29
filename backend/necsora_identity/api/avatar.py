"""Profile photo, one per user.

Each caller only reads and changes their own: the user is the `sub` of the token, so no scope is
needed. The format comes from the bytes, not from the declared Content-Type; SVG is left out on
purpose (it can carry scripts).
"""

from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from necsora_core import Principal, require_scopes
from sqlalchemy import Engine, delete, insert, select, update
from starlette.concurrency import run_in_threadpool

from ..models import UserAvatar

MAX_BYTES = 512 * 1024
TYPES = ("image/jpeg", "image/png", "image/webp")
_BINARY: dict[str, Any] = {"schema": {"type": "string", "format": "binary"}}
# The photo belongs to the person, not to an application tenant
_ACCOUNT: dict[str, Any] = {"x-necsora-account-level": True}

Caller = Annotated[Principal, Depends(require_scopes(customer=True))]


def _image_type(data: bytes) -> str | None:
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def avatar_router(engine: Engine) -> APIRouter:
    router = APIRouter(tags=["avatar"])
    table = UserAvatar.__table__

    def own(caller: Principal):
        return (table.c.customer_id == caller.customer_id, table.c.subject == caller.subject)

    def save(caller: Principal, content_type: str, data: bytes) -> None:
        values = {
            "content_type": content_type,
            "data": data,
            "updated_at": datetime.now(UTC),
        }
        with engine.begin() as connection:
            if connection.execute(update(table).where(*own(caller)).values(**values)).rowcount:
                return
            connection.execute(
                insert(table).values(
                    customer_id=caller.customer_id,
                    subject=caller.subject,
                    **values,
                )
            )

    @router.put(
        "/me/avatar",
        operation_id="putAvatar",
        summary="Set your profile photo",
        status_code=204,
        openapi_extra={
            **_ACCOUNT,
            "requestBody": {"required": True, "content": {t: _BINARY for t in TYPES}},
        },
        responses={
            413: {"description": "The image is larger than 512 KB"},
            415: {"description": "Only JPEG, PNG and WebP"},
        },
    )
    async def put_avatar(request: Request, caller: Caller) -> None:
        data = bytearray()
        async for chunk in request.stream():
            data += chunk
            if len(data) > MAX_BYTES:  # also without Content-Length (chunked)
                raise HTTPException(413, "The image is larger than 512 KB")
        content_type = _image_type(bytes(data))
        if content_type is None:
            raise HTTPException(415, "Only JPEG, PNG and WebP")
        await run_in_threadpool(save, caller, content_type, bytes(data))

    @router.get(
        "/me/avatar",
        operation_id="getAvatar",
        summary="Get your profile photo",
        response_class=Response,
        openapi_extra=_ACCOUNT,
        responses={
            200: {"description": "The photo", "content": {t: _BINARY for t in TYPES}},
            404: {"description": "No photo"},
        },
    )
    def get_avatar(caller: Caller) -> Response:
        query = select(table.c.content_type, table.c.data).where(*own(caller))
        with engine.connect() as connection:
            row = connection.execute(query).first()
        if row is None:
            raise HTTPException(404, "No photo")
        return Response(
            row.data,
            media_type=row.content_type,
            headers={"Cache-Control": "private, no-cache", "X-Content-Type-Options": "nosniff"},
        )

    @router.delete(
        "/me/avatar",
        operation_id="deleteAvatar",
        summary="Remove your photo",
        status_code=204,
        openapi_extra=_ACCOUNT,
    )
    def delete_avatar(caller: Caller) -> None:
        with engine.begin() as connection:
            connection.execute(delete(table).where(*own(caller)))

    return router
