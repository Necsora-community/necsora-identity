"""Installing and uninstalling identity in an application tenant.

A tenant needs no setup, so it works without being installed; uninstalling closes it until the
module is installed again. The data stays unless the uninstall asks to purge it.
"""

from necsora_core import ModuleInstallation, Tenant
from sqlalchemy import Engine, delete
from sqlalchemy.orm import Session

from . import COMPONENT, __version__
from .models import AgentClient, Group, GroupMember, User, module_tables


def _purge(session: Session, tenant: Tenant) -> None:
    # memberships reference their group, agents their owner
    for model in (GroupMember, Group, AgentClient, User):
        session.execute(
            delete(model).where(
                model.customer_id == tenant.customer_id, model.tenant_id == tenant.id
            )
        )


def make_installation(engine: Engine) -> ModuleInstallation:
    return ModuleInstallation(
        engine,
        module_tables,
        name=COMPONENT,
        version=__version__,
        on_purge=_purge,
        open_until_uninstalled=True,
    )
