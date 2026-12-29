"""Application entry point.

Run with:  uvicorn <package>.main:build_app --factory
"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from necsora_core import UsageMeter, create_app, installation_router, usage_router
from necsora_core.events import EventBus, broker_from_url
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker

from . import COMPONENT, DESCRIPTION, MULTI_TENANT, SCHEMA, __version__, clerk_sync, handlers
from .api import groups, identity, menus, modules, profiles, roles
from .api.avatar import avatar_router
from .clerk import Clerk
from .db import make_engine, run_migrations
from .frontend import serve_frontend
from .installation import make_installation
from .models import event_tables, usage_tables
from .settings import Settings

logger = logging.getLogger(__name__)


def build_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    engine = make_engine(settings.db_url, SCHEMA)
    bus = EventBus(
        component=COMPONENT,
        engine=engine,
        tables=event_tables,
        broker=broker_from_url(settings.bus_url),
        multi_tenant=MULTI_TENANT,
    )
    handlers.register(bus)
    if settings.necsora_identity_clerk_secret_key:
        if not settings.necsora_identity_clerk_customer:
            raise ValueError(
                "NECSORA_IDENTITY_CLERK_SECRET_KEY needs NECSORA_IDENTITY_CLERK_CUSTOMER"
            )
        clerk_sync.register(
            bus,
            Clerk(
                settings.necsora_identity_clerk_api_url, settings.necsora_identity_clerk_secret_key
            ),
            settings.necsora_identity_clerk_customer,
            settings.necsora_identity_clerk_scopes.split(),
        )
    usage = UsageMeter(engine, usage_tables)

    def database_ready() -> None:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        if settings.migrate_on_start:
            run_migrations(engine)
        if not settings.bus_url:
            logger.warning("BUS_URL is not set: events are delivered in-process only")
        await bus.start()
        try:
            yield
        finally:
            await bus.stop()
            engine.dispose()

    app = create_app(
        name=COMPONENT,
        version=__version__,
        settings=settings,
        description=DESCRIPTION,
        ready_checks={"database": database_ready},
        lifespan=lifespan,
        mcp=True,
        usage=usage,
    )
    app.state.engine = engine
    app.state.session_factory = sessionmaker(engine, expire_on_commit=False)
    app.state.bus = bus
    installation = make_installation(engine, bus)
    routers = (identity, groups, modules, roles, profiles, menus)
    for router in (module.router for module in routers):
        app.include_router(router, prefix="/v1", dependencies=[Depends(installation.require)])
    app.include_router(
        installation_router(installation, write_scope=f"{COMPONENT}:admin"), prefix="/v1"
    )
    app.include_router(usage_router(COMPONENT), prefix="/v1")
    app.include_router(avatar_router(engine), prefix="/v1")  # of the person, not of a tenant
    serve_frontend(app, settings)
    return app
