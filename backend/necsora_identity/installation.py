"""Installing and uninstalling identity in an application tenant.

A tenant needs no setup, so it works without being installed; uninstalling closes it until the
module is installed again. The data stays unless the uninstall asks to purge it.
"""

from necsora_core import ModuleInstallation, Tenant
from sqlalchemy import Engine, delete
from sqlalchemy.orm import Session

from . import COMPONENT, __version__
from .models import AgentClient, User, module_tables


def _purge(session: Session, tenant: Tenant) -> None:
    for model in (AgentClient, User):  # agents reference their owner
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
