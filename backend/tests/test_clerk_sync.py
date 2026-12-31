"""The accounts of Clerk follow the users and roles."""

import io
import json
import time
import urllib.parse
import urllib.request

import pytest
from fastapi.testclient import TestClient

from necsora_identity import COMPONENT
from necsora_identity.main import build_app

BASE = "/v1/tenants/fit-point"
SCOPE = f"{COMPONENT}:admin"
ADA = {"email": "ada@example.com", "displayName": "Ada Lovelace"}


@pytest.fixture
def clerk(monkeypatch):
    """Stands for the Clerk API: the calls made, and the accounts by email."""
    state = {"calls": [], "users": {}}

    def urlopen(request, timeout):
        url = urllib.parse.urlsplit(request.full_url)
        body = json.loads(request.data) if request.data else None
        method = request.get_method()
        state["calls"].append((method, url.path, body))
        users = state["users"]
        if method == "GET":
            email = urllib.parse.parse_qs(url.query)["email_address"][0]
            return io.BytesIO(json.dumps([users[email]] if email in users else []).encode())
        if method == "POST" and url.path == "/v1/users":
            email = body["email_address"][0]
            users[email] = {"id": "user_ada", "public_metadata": {}, "private_metadata": {}}
        if method == "PATCH":
            next(iter(users.values())).update(body)
        return io.BytesIO(b"{}")

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    return state


@pytest.fixture
def options():
    return {
        "necsora_identity_clerk_secret_key": "test-key",
        "necsora_identity_clerk_customer": "customer-a",
        "necsora_identity_clerk_scopes": f"{SCOPE} {COMPONENT}:setup",
    }


@pytest.fixture
def client(settings, issuer, clerk, options):
    app = build_app(settings.model_copy(update=options))
    issuer.install(app)
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client


def wait(client):
    """Until the outbox is empty and its events have been consumed."""
    outbox = client.app.state.bus.tables.outbox
    for _ in range(100):
        with client.app.state.engine.connect() as connection:
            if all(row.published_at for row in connection.execute(outbox.select())):
                break
        time.sleep(0.05)
    time.sleep(0.2)


def scope(clerk):
    return clerk["users"][ADA["email"]]["public_metadata"].get("scope", "").split()


def make_user_and_role(client, auth, role=SCOPE, customer="customer-a"):
    headers = auth(auth.ADMIN, auth.READ, customer=customer)
    user = client.post(f"{BASE}/users", json=ADA, headers=headers).json()
    role = client.post(f"{BASE}/roles", json={"name": role}, headers=headers).json()
    wait(client)
    return user, role, headers


def assign(client, user, role, headers):
    url = f"{BASE}/roles/{role['id']}/assignments/{user['id']}"
    response = client.put(url, headers=headers)
    assert response.is_success, response.text
    wait(client)
    return url


def test_account_scopes_and_ban(client, auth, clerk):
    user, role, headers = make_user_and_role(client, auth)
    assert clerk["users"][ADA["email"]]["id"] == "user_ada"

    url = assign(client, user, role, headers)
    assert scope(clerk) == [f"{COMPONENT}:read", SCOPE]

    client.delete(url, headers=headers)
    wait(client)
    assert scope(clerk) == []

    response = client.post(f"{BASE}/users/{user['id']}/deactivation", headers=headers)
    assert response.is_success, response.text
    wait(client)
    assert ("POST", "/v1/users/user_ada/ban", None) in clerk["calls"]

    client.post(f"{BASE}/users/{user['id']}/reactivation", headers=headers)
    wait(client)
    assert ("POST", "/v1/users/user_ada/unban", None) in clerk["calls"]


def test_an_account_stays_banned_while_a_tenant_has_the_person_off(client, auth, clerk):
    headers = auth(auth.ADMIN, auth.READ, customer="customer-a")
    urls = []
    for tenant in ("gym-a", "gym-b"):
        user = client.post(f"/v1/tenants/{tenant}/users", json=ADA, headers=headers).json()
        urls.append(f"/v1/tenants/{tenant}/users/{user['id']}")
    for url in urls:
        client.post(f"{url}/deactivation", headers=headers)
    wait(client)

    client.post(f"{urls[0]}/reactivation", headers=headers)
    wait(client)
    assert not [c for c in clerk["calls"] if c[1].endswith("/unban")]

    client.post(f"{urls[1]}/reactivation", headers=headers)
    wait(client)
    assert ("POST", "/v1/users/user_ada/unban", None) in clerk["calls"]


@pytest.mark.parametrize("change", ["delete", "rename"])
def test_a_role_that_goes_takes_its_scope(client, auth, clerk, change):
    user, role, headers = make_user_and_role(client, auth)
    assign(client, user, role, headers)
    if change == "delete":
        client.delete(f"{BASE}/roles/{role['id']}", headers=headers)
    else:
        client.patch(f"{BASE}/roles/{role['id']}", json={"name": "other"}, headers=headers)
    wait(client)
    assert scope(clerk) == []


@pytest.mark.parametrize("name", [f"{COMPONENT}:setup", "other:write"])
def test_only_allowed_scopes_are_given(client, auth, clerk, name):
    user, role, headers = make_user_and_role(client, auth, role=name)
    assign(client, user, role, headers)
    assert scope(clerk) == []


def test_other_customers_are_not_sent_to_clerk(client, auth, clerk):
    make_user_and_role(client, auth, customer="customer-b")
    assert clerk["calls"] == []


@pytest.mark.parametrize("options", [{}])
def test_off_without_a_key(client, auth, clerk):
    make_user_and_role(client, auth)
    assert clerk["calls"] == []


def test_an_event_delivered_twice_is_handled_once(client, auth, clerk):
    make_user_and_role(client, auth)
    bus = client.app.state.bus
    (_, payload), *_ = bus.broker.published
    before = len(clerk["calls"])
    subject = "necsora.necsora-identity.user.created"
    client.portal.call(bus.broker.publish, subject, payload, "again")
    assert len(clerk["calls"]) == before
