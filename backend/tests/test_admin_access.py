"""Members of identity's admin group manage their tenant without the token scope."""

import pytest
from test_groups import T

from necsora_identity import COMPONENT

SUBJECT = "idp|ada"


@pytest.fixture
def admin(auth):
    return auth(auth.READ, auth.ADMIN)


@pytest.fixture
def ada(client, admin):
    """A person in identity's admin group of the tenant fit-point."""
    assert client.put(f"{T}/installation", json={}, headers=admin).status_code == 200
    user = client.post(
        f"{T}/users",
        json={"email": "ada@example.test", "displayName": "Ada", "externalSubject": SUBJECT},
        headers=admin,
    ).json()["id"]
    groups = client.get(f"{T}/groups", params={"name": "admin"}, headers=admin).json()["items"]
    (group,) = [g for g in groups if g["module"] == COMPONENT]
    client.put(f"{T}/groups/{group['id']}/members/{user}", headers=admin)
    return user


def token(issuer, subject=SUBJECT, customer="customer-a", **claims):
    return issuer.headers(subject, scopes=(), customer=customer, **claims)


def test_an_admin_member_manages_groups_and_roles(client, issuer, ada):
    own = token(issuer)
    assert client.get(f"{T}/groups", headers=own).status_code == 200
    group = client.post(f"{T}/groups", json={"name": "Sales"}, headers=own)
    assert group.status_code == 201
    role = client.post(f"{T}/roles", json={"name": "Clerk"}, headers=own)
    assert role.status_code == 201
    path = f"{T}/roles/{role.json()['id']}/assignments/{ada}"
    assert client.put(path, headers=own).status_code == 200
    assert client.get(f"{T}/subjects/{ada}/permissions", headers=own).status_code == 200


def test_only_in_their_own_tenant_and_customer(client, issuer, ada):
    body = {"name": "x"}
    other = client.post("/v1/tenants/other/roles", json=body, headers=token(issuer))
    assert other.status_code == 403
    elsewhere = token(issuer, customer="customer-b")
    assert client.post(f"{T}/roles", json=body, headers=elsewhere).status_code == 403
    assert client.post(f"{T}/roles", json=body, headers=token(issuer, "idp|bob")).status_code == 403


def test_not_for_a_token_acting_for_someone(client, issuer, ada):
    acting = token(issuer, act={"sub": "agent-1"})
    assert client.get(f"{T}/groups", headers=acting).status_code == 403


def test_not_after_deactivation(client, issuer, admin, ada):
    client.post(f"{T}/users/{ada}/deactivation", headers=admin)
    assert client.get(f"{T}/groups", headers=token(issuer)).status_code == 403


def test_nothing_else_opens(client, issuer, ada):
    own = token(issuer)
    assert client.get(f"{T}/users", headers=own).status_code == 403
    assert client.get(f"{T}/agent-clients", headers=own).status_code == 403
    path = f"{T}/modules/billing/groups"
    assert client.put(path, json={"groups": []}, headers=own).status_code == 403
    assert client.delete(f"{T}/installation", headers=own).status_code == 403
