"""Serves the built frontend, when the image carries it.

Only `/`, `/config.js` and `/assets/*`, so that no API route is shadowed. What depends on the
installation, the Clerk key above all, is given to the pages at run time in `/config.js`: the same
image works everywhere."""

import base64
import binascii
import json
import re
from pathlib import Path

from fastapi import FastAPI, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from necsora_core import ConfigurationError

from .settings import Settings


def clerk_host(key: str) -> str:
    """The host of the Clerk instance, written in its publishable key: pk_test_<base64(host$)>."""
    match = re.fullmatch(r"pk_(?:test|live)_([A-Za-z0-9+/=_-]+)", key)
    host = ""
    if match:
        encoded = match[1] + "=" * (-len(match[1]) % 4)
        try:
            host = base64.urlsafe_b64decode(encoded).decode()
        except (binascii.Error, UnicodeDecodeError):
            host = ""
    if not re.fullmatch(r"[a-z0-9.-]+\$", host):
        raise ConfigurationError("NECSORA_IDENTITY_FRONTEND_CLERK_PUBLISHABLE_KEY is not valid")
    return host[:-1]


def security_headers(clerk_key: str) -> dict[str, str]:
    """The headers of `frontend/public/_headers`; Clerk is allowed only when it is used."""
    script = style = img = connect = extra = ""
    if clerk_key:
        host = f"https://{clerk_host(clerk_key)}"
        script = f" {host} https://challenges.cloudflare.com https://*.protect.clerk.com"
        style = " 'unsafe-inline'"
        img = " https://img.clerk.com"
        connect = f" {host} https://*.protect.clerk.com:*"
        extra = (
            "; frame-src https://challenges.cloudflare.com https://*.protect.clerk.com"
            "; worker-src 'self' blob:"
        )
    policy = (
        f"default-src 'self'; script-src 'self'{script}; style-src 'self'{style}; "
        f"img-src 'self' data:{img}; font-src 'self'; connect-src 'self'{connect}; "
        "frame-ancestors 'none'; base-uri 'self'; form-action 'self'; "
        f"object-src 'none'{extra}"
    )
    return {
        "Content-Security-Policy": policy,
        "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "strict-origin-when-cross-origin",
        "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=()",
        "Cross-Origin-Opener-Policy": "same-origin",
    }


class _Assets(StaticFiles):
    """Built files: their names carry a hash, so they never change."""

    def __init__(self, directory: Path, headers: dict[str, str]) -> None:
        super().__init__(directory=directory)
        self.headers = {**headers, "Cache-Control": "public, max-age=31536000, immutable"}

    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        response.headers.update(self.headers)
        return response


def serve_frontend(app: FastAPI, settings: Settings) -> None:
    if not settings.necsora_identity_frontend_dir:
        return
    root = Path(settings.necsora_identity_frontend_dir)
    if not (root / "index.html").is_file():
        raise ConfigurationError(f"No frontend in NECSORA_IDENTITY_FRONTEND_DIR: {root}")
    key = settings.necsora_identity_frontend_clerk_publishable_key
    headers = security_headers(key)
    config = {
        # relative to the page, which may be under a gateway path
        "apiUrl": "./",
        "identityRoute": "",
        "clerkPublishableKey": key,
        "clerkJwtTemplate": settings.necsora_identity_frontend_clerk_jwt_template,
        "tenantId": settings.necsora_identity_frontend_tenant,
        "scopeRoles": settings.necsora_identity_clerk_scopes,
        "adminOnly": settings.necsora_identity_frontend_admin_only,
    }
    script = f"window.necsoraConfig = {json.dumps(config)}\n"
    fresh = {**headers, "Cache-Control": "no-cache"}

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(root / "index.html", headers=fresh)

    @app.get("/config.js", include_in_schema=False)
    def runtime_config() -> Response:
        return Response(script, media_type="text/javascript", headers=fresh)

    app.mount("/assets", _Assets(root / "assets", headers), name="assets")
