import pytest


@pytest.fixture
def admin(auth):
    return auth(auth.READ, auth.ADMIN)


@pytest.fixture
def make(client, admin):
    """Small builders for the objects the tests need."""

    class Make:
        def org(self, slug="acme", name="Acme"):
            response = client.post(
                "/v1/organizations", json={"slug": slug, "name": name}, headers=admin
            )
            assert response.status_code == 201, response.text
            return response.json()

        def user(self, email="ada@example.test", name="Ada", **extra):
            body = {"email": email, "displayName": name, **extra}
            response = client.post("/v1/users", json=body, headers=admin)
            assert response.status_code == 201, response.text
            return response.json()

        def member(self, org, user, role="member"):
            response = client.put(
                f"/v1/organizations/{org['id']}/members/{user['id']}",
                json={"role": role},
                headers=admin,
            )
            assert response.status_code == 200, response.text
            return response.json()

        def agent(self, org, owner, name="support-bot", scopes=("necsora-catalog:read",)):
            return client.post(
                "/v1/agent-clients",
                json={
                    "organizationId": org["id"],
                    "ownerUserId": owner["id"],
                    "name": name,
                    "scopes": list(scopes),
                },
                headers=admin,
            )

    return Make()


def test_organizations(client, admin, make):
    org = make.org()
    assert set(org) == {"id", "slug", "name", "status", "createdAt"}
    assert org["status"] == "active"
    assert client.get(f"/v1/organizations/{org['id']}", headers=admin).json() == org
    assert client.get("/v1/organizations", headers=admin).json() == {
        "items": [org],
        "nextCursor": None,
    }


def test_organization_slug_is_unique_and_validated(client, admin, make):
    make.org("acme")
    duplicate = client.post("/v1/organizations", json={"slug": "acme", "name": "X"}, headers=admin)
    assert duplicate.status_code == 409
    for bad in ("Acme", "a", "-acme", "acme_corp"):
        response = client.post("/v1/organizations", json={"slug": bad, "name": "X"}, headers=admin)
        assert response.status_code == 422, bad


def test_user_email_is_normalised_and_unique(client, admin, make):
    user = make.user(email="  Ada@Example.TEST ")
    assert user["email"] == "ada@example.test"
    assert user["status"] == "active"
    again = client.post(
        "/v1/users", json={"email": "ADA@example.test", "displayName": "Other"}, headers=admin
    )
    assert again.status_code == 409
    bad = client.post("/v1/users", json={"email": "nope", "displayName": "X"}, headers=admin)
    assert bad.status_code == 422


def test_find_a_person_by_identity_provider_subject(client, admin, make):
    make.user("a@example.test", "A")
    ada = make.user("b@example.test", "B", externalSubject="user_2abc")
    found = client.get("/v1/users", params={"externalSubject": "user_2abc"}, headers=admin)
    assert [u["id"] for u in found.json()["items"]] == [ada["id"]]
    by_email = client.get("/v1/users", params={"email": "B@example.test"}, headers=admin)
    assert [u["id"] for u in by_email.json()["items"]] == [ada["id"]]
    nobody = client.get("/v1/users", params={"externalSubject": "user_none"}, headers=admin)
    assert nobody.json()["items"] == []


def test_external_subject_is_unique(client, admin, make):
    make.user("a@example.test", "A", externalSubject="user_1")
    other = make.user("b@example.test", "B")
    clash = client.patch(
        f"/v1/users/{other['id']}", json={"externalSubject": "user_1"}, headers=admin
    )
    assert clash.status_code == 409
    ok = client.patch(
        f"/v1/users/{other['id']}",
        json={"externalSubject": "user_2", "displayName": "Bee"},
        headers=admin,
    )
    assert ok.status_code == 200
    assert (ok.json()["externalSubject"], ok.json()["displayName"]) == ("user_2", "Bee")


def test_user_pagination(client, admin, make):
    ids = [make.user(f"u{i}@example.test", f"U{i}")["id"] for i in range(5)]
    seen, cursor = [], None
    while True:
        params = {"limit": 2, **({"cursor": cursor} if cursor else {})}
        page = client.get("/v1/users", params=params, headers=admin).json()
        seen += [u["id"] for u in page["items"]]
        cursor = page["nextCursor"]
        if cursor is None:
            break
    assert seen == ids


def test_members_and_roles(client, admin, make):
    org, ada, bob = (
        make.org(),
        make.user("a@example.test", "Ada"),
        make.user("b@example.test", "Bob"),
    )
    make.member(org, ada, "owner")
    make.member(org, bob, "viewer")
    changed = make.member(org, bob, "admin")  # same call changes the role
    assert changed["role"] == "admin"
    members = client.get(f"/v1/organizations/{org['id']}/members", headers=admin).json()["items"]
    assert [(m["email"], m["role"]) for m in members] == [
        ("a@example.test", "owner"),
        ("b@example.test", "admin"),
    ]
    in_org = client.get("/v1/users", params={"organizationId": org["id"]}, headers=admin)
    assert len(in_org.json()["items"]) == 2
    assert (
        client.put(
            f"/v1/organizations/{org['id']}/members/{bob['id']}",
            json={"role": "boss"},
            headers=admin,
        ).status_code
        == 422
    )


def test_last_owner_is_protected(client, admin, make):
    org, ada, bob = (
        make.org(),
        make.user("a@example.test", "Ada"),
        make.user("b@example.test", "Bob"),
    )
    make.member(org, ada, "owner")
    url = f"/v1/organizations/{org['id']}/members/{ada['id']}"
    assert client.put(url, json={"role": "member"}, headers=admin).status_code == 409
    assert client.delete(url, headers=admin).status_code == 409
    make.member(org, bob, "owner")
    assert client.put(url, json={"role": "member"}, headers=admin).status_code == 200


def test_remove_member(client, admin, make):
    org, ada = make.org(), make.user()
    make.member(org, ada)
    url = f"/v1/organizations/{org['id']}/members/{ada['id']}"
    assert client.delete(url, headers=admin).status_code == 204
    assert client.delete(url, headers=admin).status_code == 404


def test_inactive_users_and_organizations_cannot_join(client, admin, make):
    org, ada = make.org(), make.user()
    client.post(f"/v1/users/{ada['id']}/deactivation", headers=admin)
    url = f"/v1/organizations/{org['id']}/members/{ada['id']}"
    assert client.put(url, json={"role": "member"}, headers=admin).status_code == 409


def test_agent_client_lifecycle(client, admin, make):
    org, ada = make.org(), make.user()
    make.member(org, ada)
    created = make.agent(org, ada, scopes=("necsora-catalog:read", "necsora-identity:read"))
    assert created.status_code == 201
    agent = created.json()
    assert agent["status"] == "active"
    assert agent["scopes"] == ["necsora-catalog:read", "necsora-identity:read"]  # sorted
    assert agent["ownerUserId"] == ada["id"]

    listed = client.get("/v1/agent-clients", params={"organizationId": org["id"]}, headers=admin)
    assert [a["id"] for a in listed.json()["items"]] == [agent["id"]]

    revoked = client.post(f"/v1/agent-clients/{agent['id']}/revocation", headers=admin)
    assert revoked.status_code == 200
    assert revoked.json()["status"] == "revoked"
    assert revoked.json()["revokedAt"] is not None
    again = client.post(f"/v1/agent-clients/{agent['id']}/revocation", headers=admin)
    assert again.json()["revokedAt"] == revoked.json()["revokedAt"]  # repeating changes nothing

    active = client.get("/v1/agent-clients", params={"status": "active"}, headers=admin)
    assert active.json()["items"] == []


def test_agent_client_rules(client, admin, make):
    org, ada, outsider = (
        make.org(),
        make.user("a@example.test", "A"),
        make.user("o@example.test", "O"),
    )
    make.member(org, ada)
    assert make.agent(org, outsider).status_code == 409  # owner is not a member
    assert make.agent(org, ada).status_code == 201
    assert make.agent(org, ada).status_code == 409  # name already taken in the organization
    for bad in ([], ["notascope"], ["a:b", "a:b"], ["UPPER:case"]):
        assert make.agent(org, ada, name="x", scopes=bad).status_code == 422, bad


def test_deactivating_a_person_revokes_their_agents(client, admin, make):
    org, ada, bob = (
        make.org(),
        make.user("a@example.test", "Ada"),
        make.user("b@example.test", "Bob"),
    )
    make.member(org, ada)
    make.member(org, bob)
    mine = make.agent(org, ada, name="mine").json()
    theirs = make.agent(org, bob, name="theirs").json()

    response = client.post(f"/v1/users/{ada['id']}/deactivation", headers=admin)
    assert response.status_code == 200
    assert response.json()["status"] == "deactivated"
    assert (
        client.get(f"/v1/agent-clients/{mine['id']}", headers=admin).json()["status"] == "revoked"
    )
    assert (
        client.get(f"/v1/agent-clients/{theirs['id']}", headers=admin).json()["status"] == "active"
    )
    # repeating is harmless
    assert client.post(f"/v1/users/{ada['id']}/deactivation", headers=admin).status_code == 200


def test_removing_a_member_revokes_their_agents_there(client, admin, make):
    org, other = make.org("acme"), make.org("globex")
    ada, boss = make.user("a@example.test", "Ada"), make.user("b@example.test", "Boss")
    make.member(org, boss, "owner")
    make.member(org, ada)
    make.member(other, ada)
    here = make.agent(org, ada, name="here").json()
    there = make.agent(other, ada, name="there").json()
    client.delete(f"/v1/organizations/{org['id']}/members/{ada['id']}", headers=admin)
    assert (
        client.get(f"/v1/agent-clients/{here['id']}", headers=admin).json()["status"] == "revoked"
    )
    assert (
        client.get(f"/v1/agent-clients/{there['id']}", headers=admin).json()["status"] == "active"
    )


def test_requires_token(client):
    response = client.get("/v1/organizations")
    assert response.status_code == 401
    assert response.headers["content-type"] == "application/problem+json"


def test_read_scope_cannot_change_anything(client, auth, make):
    org, ada = make.org(), make.user()
    reader = auth(auth.READ)
    assert client.get("/v1/organizations", headers=reader).status_code == 200
    forbidden = client.post("/v1/organizations", json={"slug": "x1", "name": "X"}, headers=reader)
    assert forbidden.status_code == 403
    assert forbidden.json()["requiredScopes"] == [auth.ADMIN]
    assert client.post(f"/v1/users/{ada['id']}/deactivation", headers=reader).status_code == 403
    assert client.get(f"/v1/organizations/{org['id']}", headers=auth()).status_code == 403


def test_not_found_is_problem(client, admin):
    response = client.get("/v1/users/01ARZ3NDEKTSV4RRFFQ69G5FAV", headers=admin)
    assert response.status_code == 404
    assert response.json()["type"] == "https://necsora.com/problems/not-found"
