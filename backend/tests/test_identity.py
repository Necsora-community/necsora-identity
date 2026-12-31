import pytest

T = "/v1/tenants/fit-point"


@pytest.fixture
def admin(auth):
    return auth(auth.READ, auth.ADMIN)


@pytest.fixture
def make(client, admin):
    """Small builders for the objects the tests need."""

    class Make:
        def user(
            self, email="ada@example.test", name="Ada", *, tenant="fit-point", headers=None, **extra
        ):
            body = {"email": email, "displayName": name, **extra}
            response = client.post(
                f"/v1/tenants/{tenant}/users", json=body, headers=headers or admin
            )
            assert response.status_code == 201, response.text
            return response.json()

        def agent(
            self, owner, name="support-bot", scopes=("necsora-catalog:read",), tenant="fit-point"
        ):
            return client.post(
                f"/v1/tenants/{tenant}/agent-clients",
                json={"ownerUserId": owner["id"], "name": name, "scopes": list(scopes)},
                headers=admin,
            )

    return Make()


def test_a_tenant_needs_no_setup(client, admin, make):
    user = make.user(tenant="never-registered")
    assert set(user) == {
        "id", "email", "displayName", "externalSubject",
        "status", "createdAt", "deactivatedAt",
    }  # fmt: skip
    assert user["status"] == "active"
    found = client.get("/v1/tenants/never-registered/users", headers=admin).json()
    assert [u["id"] for u in found["items"]] == [user["id"]]


def test_tenants_are_isolated(client, admin, make):
    ada = make.user(tenant="gym-a")
    assert client.get(f"/v1/tenants/gym-b/users/{ada['id']}", headers=admin).status_code == 404
    assert client.get("/v1/tenants/gym-b/users", headers=admin).json()["items"] == []
    assert (
        client.post(f"/v1/tenants/gym-b/users/{ada['id']}/deactivation", headers=admin).status_code
        == 404
    )
    assert make.agent(ada, tenant="gym-b").status_code == 404  # an owner of another tenant


def test_the_same_tenant_id_under_two_customers_is_two_tenants(client, auth, make):
    marco = auth(auth.READ, auth.ADMIN, customer="marco")
    luisa = auth(auth.READ, auth.ADMIN, customer="luisa")
    ada = make.user(headers=marco)
    make.user(headers=luisa)  # the same email and tenant id: no conflict
    assert [u["id"] for u in client.get(f"{T}/users", headers=marco).json()["items"]] == [ada["id"]]
    assert client.get(f"{T}/users/{ada['id']}", headers=luisa).status_code == 404


def test_same_person_can_be_in_two_tenants(client, admin, make):
    first = make.user(tenant="gym-a", externalSubject="user_1")
    second = make.user(tenant="gym-b", externalSubject="user_1")
    assert first["id"] != second["id"]


def test_email_is_lowercased_and_unique_within_a_tenant(client, admin, make):
    user = make.user(email="Ada@Example.TEST")
    assert user["email"] == "ada@example.test"
    again = client.post(
        f"{T}/users", json={"email": "ADA@example.test", "displayName": "Other"}, headers=admin
    )
    assert again.status_code == 409
    assert (
        client.get(f"{T}/users", params={"email": "ADA@example.test"}, headers=admin).json()[
            "items"
        ][0]["id"]
        == user["id"]
    )
    for bad in ["nope", "a b@example.test", "a@b"]:
        response = client.post(f"{T}/users", json={"email": bad, "displayName": "x"}, headers=admin)
        assert response.status_code == 422, bad


def test_find_a_person_by_identity_provider_subject(client, admin, make):
    make.user("a@example.test", externalSubject="user_2abc")
    make.user("b@example.test", "Bob")
    found = client.get(f"{T}/users", params={"externalSubject": "user_2abc"}, headers=admin).json()
    assert [u["email"] for u in found["items"]] == ["a@example.test"]


def test_external_subject_is_unique_within_a_tenant(client, admin, make):
    make.user("a@example.test", externalSubject="user_1")
    duplicate = client.post(
        f"{T}/users",
        json={"email": "b@example.test", "displayName": "B", "externalSubject": "user_1"},
        headers=admin,
    )
    assert duplicate.status_code == 409
    other = make.user("b@example.test", "B")
    patched = client.patch(
        f"{T}/users/{other['id']}", json={"externalSubject": "user_1"}, headers=admin
    )
    assert patched.status_code == 409


def test_user_pagination_and_filters(client, admin, make):
    for i in range(5):
        make.user(f"u{i}@example.test", f"U{i}")
    page = client.get(f"{T}/users", params={"limit": 2}, headers=admin).json()
    assert len(page["items"]) == 2 and page["nextCursor"]
    rest = client.get(
        f"{T}/users", params={"limit": 10, "cursor": page["nextCursor"]}, headers=admin
    ).json()
    assert len(rest["items"]) == 3 and rest["nextCursor"] is None


def test_update_user(client, admin, make):
    user = make.user()
    updated = client.patch(f"{T}/users/{user['id']}", json={"displayName": "Ada L."}, headers=admin)
    assert updated.status_code == 200
    assert updated.json()["displayName"] == "Ada L."


def test_a_role_sent_by_an_old_client_is_ignored(client, admin, make):
    user = make.user(role="owner")
    assert "role" not in user
    updated = client.patch(f"{T}/users/{user['id']}", json={"role": "member"}, headers=admin)
    assert updated.status_code == 200 and "role" not in updated.json()
    assert client.post(f"{T}/users/{user['id']}/deactivation", headers=admin).status_code == 200


def test_agent_client_lifecycle(client, admin, make):
    ada = make.user()
    response = make.agent(ada, scopes=("necsora-catalog:read", "necsora-identity:read"))
    assert response.status_code == 201, response.text
    agent = response.json()
    assert agent["ownerUserId"] == ada["id"] and agent["status"] == "active"
    assert agent["scopes"] == ["necsora-catalog:read", "necsora-identity:read"]
    assert client.get(f"{T}/agent-clients/{agent['id']}", headers=admin).json() == agent
    listed = client.get(
        f"{T}/agent-clients", params={"ownerUserId": ada["id"]}, headers=admin
    ).json()
    assert [a["id"] for a in listed["items"]] == [agent["id"]]
    revoked = client.post(f"{T}/agent-clients/{agent['id']}/revocation", headers=admin).json()
    assert revoked["status"] == "revoked" and revoked["revokedAt"]
    again = client.post(f"{T}/agent-clients/{agent['id']}/revocation", headers=admin).json()
    assert again["revokedAt"] == revoked["revokedAt"]
    assert (
        client.get(f"{T}/agent-clients", params={"status": "active"}, headers=admin).json()["items"]
        == []
    )


def test_agent_client_rules(client, admin, make):
    ada = make.user()
    assert make.agent(ada).status_code == 201
    assert make.agent(ada).status_code == 409  # name is unique within the tenant
    assert make.agent(ada, name="other", scopes=("Not A Scope",)).status_code == 422
    assert make.agent(ada, name="dup", scopes=("a:b", "a:b")).status_code == 422
    assert make.agent({"id": "01ARZ3NDEKTSV4RRFFQ69G5FAV"}, name="ghost").status_code == 404
    client.post(f"{T}/users/{ada['id']}/deactivation", headers=admin)
    assert make.agent(ada, name="late").status_code == 409  # inactive owner


def test_deactivating_a_person_revokes_their_agents(client, admin, make):
    ada = make.user()
    bob = make.user("b@example.test", "Bob")
    ada_agent = make.agent(ada, "ada-bot").json()
    bob_agent = make.agent(bob, "bob-bot").json()
    assert (
        client.post(f"{T}/users/{ada['id']}/deactivation", headers=admin).json()["status"]
        == "deactivated"
    )
    assert (
        client.get(f"{T}/agent-clients/{ada_agent['id']}", headers=admin).json()["status"]
        == "revoked"
    )
    assert (
        client.get(f"{T}/agent-clients/{bob_agent['id']}", headers=admin).json()["status"]
        == "active"
    )


def test_requires_token(client):
    assert client.get(f"{T}/users").status_code == 401
    assert client.get(f"{T}/users", headers={"Authorization": "Bearer junk"}).status_code == 401


def test_token_without_customer_tenant_is_refused(client, auth):
    headers = auth(auth.READ, customer=None)
    assert client.get(f"{T}/users", headers=headers).status_code == 403


def test_read_scope_cannot_change_anything(client, auth, make):
    ada = make.user()
    read = auth(auth.READ)
    assert client.get(f"{T}/users", headers=read).status_code == 200
    body = {"email": "x@example.test", "displayName": "X"}
    assert client.post(f"{T}/users", json=body, headers=read).status_code == 403
    assert client.post(f"{T}/users/{ada['id']}/deactivation", headers=read).status_code == 403
    assert client.get(f"{T}/users", headers=auth()).status_code == 403


@pytest.mark.parametrize("bad", ["-x", "a b", "x" * 65])
def test_tenant_id_is_validated(client, admin, bad):
    assert client.get(f"/v1/tenants/{bad}/users", headers=admin).status_code in (404, 422)


def test_not_found_is_problem(client, admin):
    response = client.get(f"{T}/users/01ARZ3NDEKTSV4RRFFQ69G5FAV", headers=admin)
    assert response.status_code == 404
    assert response.headers["content-type"].startswith("application/problem+json")


def test_usage_is_counted_per_customer_and_tenant(client, auth, make):
    marco = auth(auth.READ, auth.ADMIN, customer="marco")
    luisa = auth(auth.READ, auth.ADMIN, customer="luisa")
    make.user(headers=marco)
    client.get("/v1/tenants/fit-point/users", headers=marco)
    client.get("/v1/tenants/other-gym/users", headers=marco)
    client.get("/v1/tenants/fit-point/users", headers=luisa)
    items = client.get("/v1/usage", headers=marco).json()["items"]
    by = {(i["tenantId"], i["operation"]): i["requests"] for i in items}
    assert by[("fit-point", "GET /v1/tenants/{tenantId}/users")] == 1
    assert by[("fit-point", "POST /v1/tenants/{tenantId}/users")] == 1
    assert by[("other-gym", "GET /v1/tenants/{tenantId}/users")] == 1
    assert all(i["operation"].startswith(("GET", "POST")) for i in items)
    luisa_items = client.get("/v1/usage", headers=luisa).json()["items"]
    assert sum(i["requests"] for i in luisa_items if "users" in i["operation"]) == 1


def test_calls_are_logged_per_customer_without_their_content(client, auth, make):
    marco = auth(auth.READ, auth.ADMIN, customer="marco", subject="user-1")
    luisa = auth(auth.READ, customer="luisa")
    make.user(headers=marco)
    client.get("/v1/tenants/fit-point/users?email=secret@example.com", headers=marco)
    client.get("/v1/tenants/fit-point/users", headers=luisa)

    items = client.get("/v1/calls", headers=marco).json()["items"]
    assert [i["method"] for i in items] == ["GET", "POST"]
    assert {i["subject"] for i in items} == {"user-1"}
    assert {i["tenantId"] for i in items} == {"fit-point"}
    assert all("secret" not in str(i) for i in items)  # neither the query string nor the body
    mine = client.get("/v1/calls", headers=luisa).json()["items"]
    assert [i["path"] for i in mine] == ["/v1/tenants/fit-point/users"]


def test_reactivating_a_person_gives_back_only_the_user(client, admin, make):
    ada = make.user()
    agent = make.agent(ada).json()
    group = client.post(f"{T}/groups", json={"name": "staff"}, headers=admin).json()
    client.put(f"{T}/groups/{group['id']}/members/{ada['id']}", headers=admin)
    client.post(f"{T}/users/{ada['id']}/deactivation", headers=admin)

    for _ in range(2):  # safe to repeat
        response = client.post(f"{T}/users/{ada['id']}/reactivation", headers=admin)
        assert response.status_code == 200, response.text
        assert (response.json()["status"], response.json()["deactivatedAt"]) == ("active", None)

    assert client.get(f"{T}/groups/{group['id']}/members", headers=admin).json()["items"] == []
    revoked = client.get(f"{T}/agent-clients/{agent['id']}", headers=admin).json()
    assert revoked["status"] == "revoked"
    assert client.put(f"{T}/groups/{group['id']}/members/{ada['id']}", headers=admin).is_success


def test_reactivation_is_for_admins_of_the_same_tenant(client, auth, admin, make):
    ada = make.user(tenant="gym-a")
    client.post(f"/v1/tenants/gym-a/users/{ada['id']}/deactivation", headers=admin)
    url = f"/v1/tenants/gym-a/users/{ada['id']}/reactivation"

    assert client.post(url, headers=auth(auth.READ)).status_code == 403
    other = url.replace("gym-a", "gym-b")
    assert client.post(other, headers=admin).status_code == 404
    stranger = auth(auth.READ, auth.ADMIN, customer="someone-else")
    assert client.post(url, headers=stranger).status_code == 404
    found = client.get(f"/v1/tenants/gym-a/users/{ada['id']}", headers=admin).json()
    assert found["status"] == "deactivated"


def test_a_reactivated_person_is_back_in_the_group_users(client, auth, admin, make):
    setup = auth("necsora-identity:admin")
    client.put(f"{T}/installation", json={"installed": []}, headers=setup)
    ada = make.user()
    client.post(f"{T}/users/{ada['id']}/deactivation", headers=admin)
    client.post(f"{T}/users/{ada['id']}/reactivation", headers=admin)
    groups = client.get(f"{T}/groups?name=users", headers=admin).json()["items"]
    members = client.get(f"{T}/groups/{groups[0]['id']}/members", headers=admin).json()["items"]
    assert [m["memberId"] for m in members] == [ada["id"]]
