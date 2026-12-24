"""Property-based contract tests: Schemathesis generates requests from api/openapi.yaml and
checks that every response matches the contract (status codes, content types, schemas)
and that no request causes a server error."""

from pathlib import Path

import pytest
import schemathesis
from hypothesis import HealthCheck, settings

CONTRACT = Path(__file__).parent.parent.parent / "api" / "openapi.yaml"
# Rules that OpenAPI cannot express, so that a request valid for the schema can rightly be
# answered 422: a group cannot end before it starts, and roles name only declared permissions.
CHECKS_RULES = {"createGroup", "updateGroup", "createRole", "updateRole", "setUpModulePermissions"}
CHECKS_RULES |= {"createProfile", "updateProfile"}
CHECKS_RULES |= {"createMenuItem", "updateMenuItem"}  # which URLs are links


@pytest.fixture
def api_schema(settings, issuer, app_factory):
    app = app_factory(settings)
    issuer.install(app)
    schema = schemathesis.openapi.from_path(CONTRACT)
    schema.app = app  # Schemathesis runs the app lifespan (migrations, event bus, MCP)
    return schema


schema = schemathesis.pytest.from_fixture("api_schema")


@schema.parametrize()
@settings(max_examples=30, deadline=None, suppress_health_check=list(HealthCheck))
def test_api_conforms_to_contract(case, auth):
    # Every request carries a valid token, so Schemathesis' "invalid request must be
    # rejected" check would misfire on cases it generated without one.
    excluded = [schemathesis.checks.negative_data_rejection]
    if case.operation.definition.raw.get("operationId") in CHECKS_RULES:
        excluded.append(schemathesis.specs.openapi.checks.positive_data_acceptance)
    headers = auth(auth.READ, auth.ADMIN, auth.SETUP)
    case.call_and_validate(headers=headers, excluded_checks=excluded)
