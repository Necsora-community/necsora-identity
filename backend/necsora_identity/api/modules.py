"""Setup operations: what a module declares when it is set up in a tenant.

Only modules call these, with the setup scope; tenant administrators cannot.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Response
from necsora_core import Conflict, Principal, Problem, Tenant, TenantDep, require_scopes
from pydantic import Field
from sqlalchemy.exc import IntegrityError

from .. import COMPONENT, modules
from ..db import lock_tenant
from .common import BusDep, CamelModel, SessionDep
from .groups import GroupOut, Name

router = APIRouter(prefix="/tenants/{tenantId}")

CanSetUp = Annotated[Principal, Depends(require_scopes(f"{COMPONENT}:setup", customer=True))]
ModuleName = Annotated[str, Path(max_length=64, pattern="^[a-z][a-z0-9]*(-[a-z0-9]+)*$")]


class ModuleGroupsSetup(CamelModel):
    groups: list[Name] = Field(max_length=100, description="The full list, possibly empty")


class ModuleGroups(CamelModel):
    items: list[GroupOut]


def check_other_module(module: str) -> None:
    if module == COMPONENT:
        raise Conflict(f"{COMPONENT} manages its own groups and permissions")


def check_case(names: list[str], what: str) -> None:
    """Names that are equal but for their case are a mistake of the module."""
    if len({n.casefold() for n in names}) != len(set(names)):
        detail = f"Two {what} differ only in case"
        raise Problem(422, "invalid-names", "Invalid names", detail)


@router.put(
    "/modules/{module}/groups",
    response_model=ModuleGroups,
    operation_id="setUpModuleGroups",
    summary="Set the predefined groups of a module",
    tags=["modules"],
)
def set_up_module_groups(
    module: ModuleName,
    body: ModuleGroupsSetup,
    principal: CanSetUp,
    tenant: TenantDep,
    session: SessionDep,
    bus: BusDep,
) -> ModuleGroups:
    """Requires scope `necsora-identity:setup`. Send the full list: a group left out becomes
    ordinary. Safe to repeat."""
    check_other_module(module)
    check_case(body.groups, "group names")

    def work() -> list:
        return modules.set_up_groups(session, bus, tenant, module, body.groups)

    rows = run_setup(session, tenant, work)
    return ModuleGroups(items=[GroupOut.model_validate(r) for r in rows])


@router.delete(
    "/modules/{module}/groups",
    status_code=204,
    operation_id="removeModuleGroups",
    summary="Withdraw all predefined groups of a module",
    tags=["modules"],
)
def remove_module_groups(
    module: ModuleName,
    principal: CanSetUp,
    tenant: TenantDep,
    session: SessionDep,
    bus: BusDep,
) -> Response:
    """Requires scope `necsora-identity:setup`. The groups become ordinary and keep their
    members. Safe to repeat."""
    check_other_module(module)
    run_setup(session, tenant, lambda: modules.remove_groups(session, bus, tenant, module))
    return Response(status_code=204)


def run_setup(session, tenant: Tenant, work):
    """Run and commit ``work``, one setup of the tenant at a time. If another call changed the
    same things in the meantime, a unique constraint fails: run it again, on what is there now."""
    for _ in range(3):
        try:
            lock_tenant(session, tenant.customer_id, tenant.id)
            result = work()
            session.commit()
            return result
        except IntegrityError:
            session.rollback()
    raise Conflict("The tenant is being changed at the same time: retry")
