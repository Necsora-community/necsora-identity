"""The admin and users groups every module has."""

import pytest
from test_groups import Make, T
from test_module_groups import Module, get, listed
from test_roles import ISSUE, Roles

from necsora_identity import COMPONENT


@pytest.fixture
def headers(auth):
    return auth(auth.READ, auth.ADMIN)


@pytest.fixture
def make(client, headers):
    return Make(client, headers)


@pytest.fixture
def module(client, auth):
    return Module(client, auth(f"{COMPONENT}:setup"))


@pytest.fixture
def roles(client, headers, auth):
    return Roles(client, headers, auth(f"{COMPONENT}:setup"))


def test_every_module_gets_admin_and_users(client, headers, module):
    assert sorted(module.ids()) == ["admin", "users"]
    assert all(g["predefined"] and g["module"] == "billing" for g in listed(client, headers))


def test_declaring_them_or_leaving_them_out_changes_nothing(module):
    first = module.ids("Admin", "Editors")
    assert sorted(first) == ["Editors", "admin", "users"]
    again = module.ids("users")
    assert again == {name: first[name] for name in ("admin", "users")}


def test_each_module_has_its_own_pair(client, headers, module, make):
    own = make.group("admin").json()["id"]
    billing = module.ids()
    reports = module.ids(module="reports")
    assert len({own, *billing.values(), *reports.values()}) == 5
    user = make.user()
    make.add(billing["admin"], user)
    assert make.members(reports["admin"]) == {}
    for body in ({"name": "x"}, {"validTo": "2999-01-01"}):
        response = client.patch(f"{T}/groups/{billing['admin']}", json=body, headers=headers)
        assert response.status_code == 409
    assert client.delete(f"{T}/groups/{billing['users']}", headers=headers).status_code == 409


def test_removing_the_module_makes_them_ordinary(client, headers, module):
    ids = module.ids()
    assert module.remove().status_code == 204
    assert get(client, headers, ids["admin"])["name"] == "admin (billing)"
    assert get(client, headers, ids["users"])["name"] == "users (billing)"


def test_identity_manages_its_own_groups(module, roles):
    assert module.set_up(module=COMPONENT).status_code == 409
    assert module.remove(module=COMPONENT).status_code == 409
    assert roles.set_up(module=COMPONENT).status_code == 409
    assert roles.remove_module(module=COMPONENT).status_code == 409


def test_admin_members_have_every_permission_of_their_module(client, headers, module, make, roles):
    groups = module.ids()
    roles.set_up()
    user = make.user()
    make.add(groups["admin"], user)
    assert roles.allowed(user) is True
    assert roles.allowed(user, {**ISSUE, "name": "refund"}) is False
    roles.set_up(functions=["issue-invoice", "refund"])  # declared later
    assert roles.allowed(user, {**ISSUE, "name": "refund"}) is True
    roles.set_up(functions=["run"], module="reports")
    assert roles.allowed(user, {"module": "reports", "kind": "function", "name": "run"}) is False
    source = roles.permissions_of(user).json()["items"][0]["sources"]
    assert source == [
        {"roleId": None, "via": "admin-group", "groupId": groups["admin"], "profileId": None}
    ]


def test_an_admin_agent_stays_within_its_scopes(client, headers, module, make, roles):
    groups = module.ids()
    roles.set_up()
    agent = client.post(
        f"{T}/agent-clients",
        json={"ownerUserId": make.user(), "name": "bot", "scopes": ["billing:read"]},
        headers=headers,
    ).json()["id"]
    make.add(groups["admin"], agent)
    assert roles.allowed(agent) is False
    assert roles.allowed(agent, {"module": "billing", "kind": "data", "name": "invoices"}) is True


def test_users_membership_alone_grants_nothing(module, make, roles):
    groups = module.ids()
    roles.set_up()
    user = make.user()
    make.add(groups["users"], user)
    assert roles.allowed(user) is False
