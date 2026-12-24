"""Roles, the permissions modules declare, assignments and checks."""

import pytest
from test_groups import UNKNOWN, Make, T, today

from necsora_identity import COMPONENT

ISSUE = {"module": "billing", "kind": "function", "name": "issue-invoice"}
INVOICES = {"module": "billing", "kind": "data", "name": "invoices"}


@pytest.fixture
def headers(auth):
    return auth(auth.READ, auth.ADMIN)


@pytest.fixture
def make(client, headers):
    return Make(client, headers)


class Roles:
    def __init__(self, client, headers, setup_headers):
        self.client, self.headers, self.setup_headers = client, headers, setup_headers

    def set_up(self, functions=("issue-invoice",), data=("invoices",), roles=(), module="billing"):
        body = {
            "functions": [{"name": n, "scope": f"{module}:write"} for n in functions],
            "data": [{"name": n, "scope": f"{module}:read"} for n in data],
            "roles": [
                {"name": name, "permissions": [{"kind": "function", "name": f} for f in granted]}
                for name, granted in roles
            ],
        }
        return self.client.put(
            f"{T}/modules/{module}/permissions", json=body, headers=self.setup_headers
        )

    def remove_module(self, module="billing"):
        return self.client.delete(f"{T}/modules/{module}/permissions", headers=self.setup_headers)

    def create(self, name="Clerk", *permissions):
        body = {"name": name, "permissions": list(permissions)}
        return self.client.post(f"{T}/roles", json=body, headers=self.headers)

    def role(self, name="Clerk", *permissions):
        response = self.create(name, *permissions)
        assert response.status_code == 201, response.text
        return response.json()["id"]

    def get(self, role):
        return self.client.get(f"{T}/roles/{role}", headers=self.headers).json()

    def update(self, role, **body):
        return self.client.patch(f"{T}/roles/{role}", json=body, headers=self.headers)

    def delete(self, role):
        return self.client.delete(f"{T}/roles/{role}", headers=self.headers)

    def assign(self, role, subject):
        return self.client.put(f"{T}/roles/{role}/assignments/{subject}", headers=self.headers)

    def unassign(self, role, subject):
        return self.client.delete(f"{T}/roles/{role}/assignments/{subject}", headers=self.headers)

    def assigned(self, role):
        response = self.client.get(f"{T}/roles/{role}/assignments", headers=self.headers)
        return {a["subjectId"]: a["subjectType"] for a in response.json()["items"]}

    def check(self, subject, permission=ISSUE):
        return self.client.get(
            f"{T}/subjects/{subject}/permission-check", params=permission, headers=self.headers
        )

    def allowed(self, subject, permission=ISSUE):
        return self.check(subject, permission).json()["allowed"]

    def permissions_of(self, subject, **params):
        return self.client.get(
            f"{T}/subjects/{subject}/permissions", params=params, headers=self.headers
        )


@pytest.fixture
def roles(client, headers, auth):
    return Roles(client, headers, auth(f"{COMPONENT}:setup"))


# ---- Declarations and roles ---------------------------------------------------------------


def test_setup_declares_permissions_and_predefined_roles(client, headers, roles):
    response = roles.set_up(roles=[("accountant", ["issue-invoice"])])
    assert response.status_code == 200
    body = response.json()
    assert [(p["kind"], p["name"], p["scope"]) for p in body["permissions"]] == [
        ("data", "invoices", "billing:read"),
        ("function", "issue-invoice", "billing:write"),
    ]
    (role,) = body["roles"]
    assert (role["name"], role["module"], role["predefined"]) == ("accountant", "billing", True)
    assert role["permissions"] == [ISSUE]
    assert roles.set_up(roles=[("accountant", ["issue-invoice"])]).json() == body
    declared = client.get(f"{T}/permissions", headers=headers).json()["items"]
    assert declared == body["permissions"]
    first = client.get(f"{T}/permissions", params={"limit": 1}, headers=headers).json()
    rest = client.get(
        f"{T}/permissions", params={"cursor": first["nextCursor"]}, headers=headers
    ).json()
    assert first["items"] + rest["items"] == declared and rest["nextCursor"] is None


def test_module_setup_needs_its_scope(client, headers, roles):
    body = {"functions": [], "data": [], "roles": []}
    path = f"{T}/modules/billing/permissions"
    assert client.put(path, json=body, headers=headers).status_code == 403
    assert client.delete(path, headers=headers).status_code == 403


def test_invalid_declarations(roles):
    assert roles.set_up(functions=["Issue"]).status_code == 422
    assert roles.set_up(roles=[("r", ["unknown"])]).status_code == 422
    assert roles.set_up(roles=[("r", []), ("R", [])]).status_code == 422
    assert roles.set_up(functions=["a", "a"]).status_code == 422


def test_roles_of_the_tenant(client, headers, roles):
    roles.set_up()
    assert roles.create("x", {**ISSUE, "name": "unknown"}).status_code == 422
    assert roles.create("").status_code == 422
    assert roles.create("x" * 101).status_code == 422
    response = roles.create("Clerk", ISSUE, INVOICES, ISSUE)
    assert response.status_code == 201
    role = response.json()
    assert role["module"] is None and role["predefined"] is False
    assert role["permissions"] == [INVOICES, ISSUE]
    assert roles.create("CLERK").status_code == 409
    other = roles.role("Other")
    assert roles.update(other, name="clerk").status_code == 409
    changed = roles.update(other, name="Auditor", permissions=[INVOICES]).json()
    assert (changed["name"], changed["permissions"]) == ("Auditor", [INVOICES])
    assert roles.update(other, name=None).status_code == 422
    found = client.get(f"{T}/roles", params={"name": "auditor"}, headers=headers).json()
    assert [r["id"] for r in found["items"]] == [other]
    assert roles.delete(other).status_code == 204
    assert roles.delete(other).status_code == 404


def test_predefined_roles_cannot_be_changed(client, headers, roles):
    predefined = roles.set_up(roles=[("Clerk", [])]).json()["roles"][0]["id"]
    assert roles.create("Clerk").status_code == 201  # the tenant's own may share the name
    assert roles.update(predefined, name="x").status_code == 409
    assert roles.delete(predefined).status_code == 409
    by_module = client.get(f"{T}/roles", params={"module": "billing"}, headers=headers).json()
    assert [r["id"] for r in by_module["items"]] == [predefined]


def test_a_withdrawn_role_becomes_ordinary_and_keeps_assignments(roles, make):
    set_up = roles.set_up(roles=[("accountant", ["issue-invoice"]), ("viewer", [])])
    accountant, viewer = (r["id"] for r in set_up.json()["roles"])
    user = make.user()
    roles.assign(accountant, user)
    roles.set_up(roles=[("viewer", [])])
    assert roles.get(accountant)["name"] == "accountant (billing)"
    assert roles.get(accountant)["predefined"] is False
    assert roles.assigned(accountant) == {user: "user"}
    assert roles.remove_module().status_code == 204
    assert roles.remove_module().status_code == 204
    assert roles.get(viewer)["name"] == "viewer (billing)"


def test_a_role_keeps_a_withdrawn_permission(roles, make):
    roles.set_up()
    clerk = roles.role("Clerk", ISSUE)
    user = make.user()
    roles.assign(clerk, user)
    roles.remove_module()
    assert roles.allowed(user) is False
    assert roles.update(clerk, permissions=[ISSUE]).status_code == 200  # already there
    assert roles.create("New", ISSUE).status_code == 422
    roles.set_up()
    assert roles.allowed(user) is True


# ---- Assignments --------------------------------------------------------------------------


def test_assign_and_unassign(client, headers, roles, make):
    clerk = roles.role()
    user = make.user()
    agent = make.agent(user)
    group = make.group().json()["id"]
    for subject in (user, agent, group, user):
        assert roles.assign(clerk, subject).status_code == 200
    assert roles.assigned(clerk) == {user: "user", agent: "agent", group: "group"}
    assert roles.unassign(clerk, agent).status_code == 204
    assert roles.unassign(clerk, agent).status_code == 204
    assert roles.assign(clerk, UNKNOWN).status_code == 404
    assert roles.unassign(clerk, UNKNOWN).status_code == 404
    assert roles.assign(UNKNOWN, user).status_code == 404
    other = client.get(f"/v1/tenants/other/roles/{clerk}", headers=headers)
    assert other.status_code == 404


def test_deactivation_revocation_and_group_deletion_drop_assignments(client, headers, roles, make):
    clerk = roles.role()
    user = make.user()
    agent = make.agent(user)
    other = make.user("b@example.test")
    bot = make.agent(other, "other-bot")
    group = make.group().json()["id"]
    for subject in (user, agent, bot, group):
        roles.assign(clerk, subject)
    client.post(f"{T}/agent-clients/{bot}/revocation", headers=headers)
    client.post(f"{T}/users/{user}/deactivation", headers=headers)
    client.delete(f"{T}/groups/{group}", headers=headers)
    assert roles.assigned(clerk) == {}
    assert roles.assign(clerk, user).status_code == 409
    assert roles.assign(clerk, bot).status_code == 409


def test_deleting_a_role_drops_its_assignments(roles, make):
    roles.set_up()
    clerk = roles.role("Clerk", ISSUE)
    user = make.user()
    roles.assign(clerk, user)
    roles.delete(clerk)
    assert roles.allowed(user) is False


# ---- Checks -------------------------------------------------------------------------------


def test_check_direct_and_through_groups(roles, make):
    roles.set_up()
    clerk = roles.role("Clerk", ISSUE)
    user = make.user()
    assert roles.check(user).json() == {"allowed": False}
    roles.assign(clerk, user)
    assert roles.allowed(user) is True
    assert roles.allowed(user, INVOICES) is False
    assert roles.allowed(user, {**ISSUE, "name": "unknown"}) is False
    roles.unassign(clerk, user)
    assert roles.allowed(user) is False
    group = make.group().json()["id"]
    make.add(group, user)
    roles.assign(clerk, group)
    assert roles.allowed(user) is True
    assert roles.check(group).status_code == 404  # a check is for a user or an agent
    assert roles.check(UNKNOWN).status_code == 404


@pytest.mark.parametrize("start,end", [(-10, -1), (1, 10)])
def test_a_group_outside_its_dates_gives_nothing(roles, make, start, end):
    roles.set_up()
    clerk = roles.role("Clerk", ISSUE)
    user = make.user()
    group = make.group(validFrom=today(start), validTo=today(end)).json()["id"]
    make.add(group, user)
    roles.assign(clerk, group)
    assert roles.allowed(user) is False


def test_an_agent_needs_the_role_and_the_scope(client, headers, roles, make):
    roles.set_up()
    clerk = roles.role("Clerk", ISSUE, INVOICES)
    owner = make.user()
    agent = client.post(
        f"{T}/agent-clients",
        json={"ownerUserId": owner, "name": "bot", "scopes": ["billing:read"]},
        headers=headers,
    ).json()["id"]
    assert roles.allowed(agent, INVOICES) is False
    roles.assign(clerk, agent)
    assert roles.allowed(agent, INVOICES) is True
    assert roles.allowed(agent) is False
    client.post(f"{T}/agent-clients/{agent}/revocation", headers=headers)
    assert roles.allowed(agent, INVOICES) is False


def test_permissions_of_a_subject_with_their_sources(roles, make):
    roles.set_up()
    direct = roles.role("Direct", ISSUE)
    through = roles.role("Through", ISSUE, INVOICES)
    user = make.user()
    group = make.group().json()["id"]
    make.add(group, user)
    roles.assign(direct, user)
    roles.assign(through, group)
    response = roles.permissions_of(user)
    assert response.status_code == 200
    invoices, issue = response.json()["items"]
    assert invoices == {
        **INVOICES,
        "sources": [{"roleId": through, "via": "group", "groupId": group, "profileId": None}],
    }
    assert issue["sources"] == [
        {"roleId": direct, "via": "direct", "groupId": None, "profileId": None},
        {"roleId": through, "via": "group", "groupId": group, "profileId": None},
    ]
    first = roles.permissions_of(user, limit=1).json()
    rest = roles.permissions_of(user, cursor=first["nextCursor"]).json()
    assert first["items"] + rest["items"] == [invoices, issue]
    assert rest["nextCursor"] is None
