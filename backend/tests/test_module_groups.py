"""Predefined groups that modules create when they are set up in a tenant."""

import pytest
from test_groups import Make, T

from necsora_identity import COMPONENT

SETUP = f"{COMPONENT}:setup"


@pytest.fixture
def headers(auth):
    return auth(auth.READ, auth.ADMIN)


@pytest.fixture
def make(client, headers):
    return Make(client, headers)


class Module:
    def __init__(self, client, headers):
        self.client, self.headers = client, headers

    def set_up(self, *names, module="billing", tenant=T):
        return self.client.put(
            f"{tenant}/modules/{module}/groups", json={"groups": list(names)}, headers=self.headers
        )

    def declared(self, *names, **kwargs):
        """The ids of the groups the module declared, without admin and users."""
        found = self.ids(*names, **kwargs)
        return {n: i for n, i in found.items() if n not in ("admin", "users")}

    def ids(self, *names, **kwargs):
        response = self.set_up(*names, **kwargs)
        assert response.status_code == 200, response.text
        return {g["name"]: g["id"] for g in response.json()["items"]}

    def remove(self, module="billing"):
        return self.client.delete(f"{T}/modules/{module}/groups", headers=self.headers)


@pytest.fixture
def module(client, auth):
    return Module(client, auth(SETUP))


def listed(client, headers, tenant=T):
    return client.get(f"{tenant}/groups", headers=headers).json()["items"]


def get(client, headers, group):
    return client.get(f"{T}/groups/{group}", headers=headers).json()


def test_setup_creates_predefined_groups_in_that_tenant_only(client, headers, module):
    response = module.set_up("Editors", "Viewers")
    assert response.status_code == 200
    groups = [g for g in response.json()["items"] if g["name"] not in ("admin", "users")]
    assert [(g["name"], g["module"], g["predefined"], g["validTo"]) for g in groups] == [
        ("Editors", "billing", True, None),
        ("Viewers", "billing", True, None),
    ]
    assert listed(client, headers) == response.json()["items"]
    assert listed(client, headers, "/v1/tenants/other") == []


def test_setup_can_be_repeated(module, make):
    first = module.declared("Editors")
    user = make.user()
    assert make.add(first["Editors"], user).status_code == 200
    assert module.declared("Editors", "Editors") == first
    assert make.members(first["Editors"]) == {user: "user"}
    assert make.remove(first["Editors"], user).status_code == 204


def test_a_setup_can_change_the_case_of_a_name(module):
    first = module.declared("Editors")
    assert module.declared("editors") == {"editors": first["Editors"]}


def test_modules_and_tenant_keep_their_groups_apart(client, headers, module, make):
    own = make.group("Editors").json()
    billing = module.declared("Editors")["Editors"]
    reports = module.declared("Editors", module="reports")["Editors"]
    assert len({own["id"], billing, reports}) == 3
    assert get(client, headers, own["id"]) == own
    assert own["module"] is None and own["predefined"] is False
    by_name = client.get(f"{T}/groups", params={"name": "editors"}, headers=headers)
    assert len(by_name.json()["items"]) == 3


@pytest.mark.parametrize("names", [["A", "a"], [""], ["x" * 101]])
def test_invalid_group_names(module, names):
    assert module.set_up(*names).status_code == 422


@pytest.mark.parametrize("name", ["Billing", "1x", "a_b", "a-", "x" * 65])
def test_invalid_module_names(module, name):
    assert module.set_up("Editors", module=name).status_code == 422


def test_only_the_setup_scope_may_declare(client, headers):
    path = f"{T}/modules/billing/groups"
    assert client.put(path, json={"groups": []}, headers=headers).status_code == 403
    assert client.delete(path, headers=headers).status_code == 403


def test_setup_needs_identity_installed(client, headers, module):
    client.delete(f"{T}/installation", headers=headers)
    assert module.set_up("Editors").status_code == 409


def test_predefined_groups_cannot_be_changed_or_deleted(client, headers, module):
    group = module.declared("Editors")["Editors"]
    before = get(client, headers, group)
    for body in ({"name": "Other"}, {"validTo": "2999-01-01"}, {"validFrom": "2000-01-01"}):
        response = client.patch(f"{T}/groups/{group}", json=body, headers=headers)
        assert response.status_code == 409 and "billing" in response.json()["detail"]
    response = client.delete(f"{T}/groups/{group}", headers=headers)
    assert response.status_code == 409 and "billing" in response.json()["detail"]
    assert get(client, headers, group) == before


def test_a_withdrawn_group_becomes_ordinary(client, headers, module, make):
    ids = module.declared("Editors", "Viewers")
    user = make.user()
    make.add(ids["Editors"], user)
    module.declared("Viewers")
    group = get(client, headers, ids["Editors"])
    assert (group["name"], group["module"], group["predefined"]) == (
        "Editors (billing)",
        None,
        False,
    )
    assert make.members(ids["Editors"]) == {user: "user"}
    assert client.delete(f"{T}/groups/{ids['Editors']}", headers=headers).status_code == 204
    assert get(client, headers, ids["Viewers"])["predefined"] is True


def test_withdrawn_names_stay_unique_and_fit(client, headers, module, make):
    make.group("Editors (billing)")
    make.group("editors (billing) 2")
    long = "x" * 100
    ids = module.declared("Editors", long)
    assert module.remove().status_code == 204
    assert module.remove().status_code == 204
    assert get(client, headers, ids["Editors"])["name"] == "Editors (billing) 3"
    assert get(client, headers, ids[long])["name"] == "x" * 90 + " (billing)"


def test_declaring_again_creates_a_new_group(module, make):
    old = module.declared("Editors")["Editors"]
    make.add(old, make.user())
    module.remove()
    new = module.declared("Editors")["Editors"]
    assert new != old and make.members(new) == {}
