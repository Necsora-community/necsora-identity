"""Installing and uninstalling identity in an application tenant.

A tenant needs no setup, so it works without being installed; uninstalling closes it until the
module is installed again. The data stays unless the uninstall asks to purge it.
"""

from necsora_core import ModuleInstallation, Tenant
from necsora_core.events import EventBus
from sqlalchemy import Engine, delete
from sqlalchemy.orm import Session

from . import COMPONENT, __version__, default_menu, modules
from .models import (
    AgentClient,
    Group,
    GroupInheritance,
    GroupMember,
    MenuItem,
    MenuItemRole,
    Permission,
    Profile,
    ProfileAssignment,
    ProfileRole,
    Role,
    RoleAssignment,
    RolePermission,
    User,
    module_tables,
)


def _purge(session: Session, tenant: Tenant) -> None:
    # in the order of their references
    for model in (
        ProfileAssignment,
        ProfileRole,
        Profile,
        MenuItemRole,
        MenuItem,
        RoleAssignment,
        RolePermission,
        Role,
        Permission,
        GroupMember,
        GroupInheritance,
        Group,
        AgentClient,
        User,
    ):
        session.execute(
            delete(model).where(
                model.customer_id == tenant.customer_id, model.tenant_id == tenant.id
            )
        )


def make_installation(engine: Engine, bus: EventBus) -> ModuleInstallation:
    def on_install(session: Session, tenant: Tenant, previous_version: str | None) -> None:
        modules.set_up_groups(session, bus, tenant, COMPONENT, [])  # admin and users
        default_menu.set_up(session, bus, tenant)

    return ModuleInstallation(
        engine,
        module_tables,
        name=COMPONENT,
        version=__version__,
        on_install=on_install,
        on_purge=_purge,
        open_until_uninstalled=True,
    )
