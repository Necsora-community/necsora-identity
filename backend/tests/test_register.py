"""Registering the signed-in person, and the default group of new users."""

import pytest

BASE = "/v1/tenants/fit-point"
READ = "necsora-identity:read"
ADMIN = "necsora-identity:admin"


@pytest.fixture
def me(issuer):
    def headers(subject="user_1", email="Ada@Example.com", verified=True, **extra):
        claims = {"email": email, "email_verified": verified, "name": "Ada Lovelace", **extra}
        return issuer.headers(subject, scopes=[READ], customer="customer-a", **claims)

    return headers


def users_group_members(client, auth):
    headers = auth(READ)
    groups = client.get(f"{BASE}/groups?name=users", headers=headers).json()["items"]
    members = client.get(f"{BASE}/groups/{groups[0]['id']}/members", headers=headers).json()
    return [m["memberId"] for m in members["items"]]


def test_first_sign_in_creates_the_user_in_the_users_group(client, auth, me):
    user = client.put(f"{BASE}/me", headers=me()).json()
    assert (user["email"], user["displayName"]) == ("ada@example.com", "Ada Lovelace")
    assert user["externalSubject"] == "user_1"
    assert client.put(f"{BASE}/me", headers=me()).json()["id"] == user["id"]
    assert users_group_members(client, auth) == [user["id"]]


def test_a_user_created_by_an_admin_is_linked_by_email(client, auth, me):
    client.put(f"{BASE}/installation", json={"installed": []}, headers=auth(ADMIN))
    body = {"email": "ada@example.com", "displayName": "Ada"}
    created = client.post(f"{BASE}/users", json=body, headers=auth(ADMIN)).json()
    assert users_group_members(client, auth) == [created["id"]]

    user = client.put(f"{BASE}/me", headers=me()).json()
    assert (user["id"], user["externalSubject"]) == (created["id"], "user_1")
    # another account with the same email does not take it over
    assert client.put(f"{BASE}/me", headers=me("user_2")).status_code == 409


@pytest.mark.parametrize("claims", [{"verified": False}, {"email": ""}])
def test_without_a_verified_email_nobody_is_registered(client, auth, me, claims):
    assert client.put(f"{BASE}/me", headers=me(**claims)).status_code == 409
    assert client.get(f"{BASE}/users", headers=auth(READ)).json()["items"] == []


def test_a_deactivated_user_stays_deactivated(client, auth, me):
    user = client.put(f"{BASE}/me", headers=me()).json()
    client.post(f"{BASE}/users/{user['id']}/deactivation", headers=auth(ADMIN))
    again = client.put(f"{BASE}/me", headers=me())
    assert (again.status_code, again.json()["status"]) == (200, "deactivated")


def test_an_agent_cannot_register(client, me):
    headers = me(act={"sub": "agent_1"})
    assert client.put(f"{BASE}/me", headers=headers).status_code == 403


def test_the_first_sign_in_creates_the_default_menu(client, auth, me):
    client.put(f"{BASE}/me", headers=me())
    items = client.get(f"{BASE}/menu-items", headers=auth(READ)).json()["items"]
    assert "admin" in {item["description"] for item in items}
