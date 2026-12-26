"""Uninstalling closes the tenant and keeps its data; purging deletes it."""

BASE = "/v1/tenants/fit-point"


def test_uninstall_reinstall_and_purge(client, auth):
    headers = auth(auth.READ, auth.ADMIN)
    body = {"email": "a@example.test", "displayName": "Ada"}
    assert client.post(f"{BASE}/users", json=body, headers=headers).status_code == 201
    other = "/v1/tenants/other/users"
    assert client.post(other, json=body, headers=headers).status_code == 201

    def users(path=f"{BASE}/users"):
        return client.get(path, headers=headers)

    assert client.delete(f"{BASE}/installation", headers=headers).status_code == 204
    assert users().status_code == 409
    client.put(f"{BASE}/installation", json={}, headers=headers)
    assert len(users().json()["items"]) == 1  # the data was kept

    client.delete(f"{BASE}/installation?purge=true", headers=headers)
    client.put(f"{BASE}/installation", json={}, headers=headers)
    assert users().json()["items"] == []
    assert len(users(other).json()["items"]) == 1  # only that tenant


def test_purge_deletes_groups_and_memberships(client, auth):
    headers = auth(auth.READ, auth.ADMIN)
    made = {}
    for tenant in (BASE, "/v1/tenants/other"):
        user = client.post(
            f"{tenant}/users",
            json={"email": "a@example.test", "displayName": "Ada"},
            headers=headers,
        ).json()["id"]
        group = client.post(f"{tenant}/groups", json={"name": "Sales"}, headers=headers).json()
        client.put(f"{tenant}/groups/{group['id']}/members/{user}", headers=headers)
        made[tenant] = group["id"]

    assert client.delete(f"{BASE}/installation?purge=true", headers=headers).status_code == 204
    client.put(f"{BASE}/installation", json={}, headers=headers)

    left = client.get(f"{BASE}/groups", headers=headers).json()["items"]
    assert [g["name"] for g in left] == ["admin", "users"]  # identity's own, created again
    other = "/v1/tenants/other"
    members = client.get(f"{other}/groups/{made[other]}/members", headers=headers).json()
    assert len(members["items"]) == 1


def test_installing_needs_the_admin_scope(client, auth):
    response = client.delete(f"{BASE}/installation", headers=auth(auth.READ))
    assert response.status_code == 403


def test_purge_deletes_predefined_groups(client, auth):
    headers = auth(auth.READ, auth.ADMIN, auth.SETUP)
    path = f"{BASE}/modules/billing/groups"

    def editors():
        items = client.put(path, json={"groups": ["Editors"]}, headers=headers).json()["items"]
        return next(g for g in items if g["name"] == "Editors")

    first = editors()
    client.delete(f"{BASE}/installation?purge=true", headers=headers)
    client.put(f"{BASE}/installation", json={}, headers=headers)
    left = client.get(f"{BASE}/groups", headers=headers).json()["items"]
    assert "Editors" not in [g["name"] for g in left]
    assert editors()["id"] != first["id"]


def test_purge_deletes_roles_and_declarations_of_that_tenant_only(client, auth):
    headers = auth(auth.READ, auth.ADMIN, auth.SETUP)
    body = {"functions": [{"name": "run", "scope": "billing:write"}], "data": [], "roles": []}
    other = "/v1/tenants/other"
    for tenant in (BASE, other):
        client.put(f"{tenant}/modules/billing/permissions", json=body, headers=headers)
        role = client.post(f"{tenant}/roles", json={"name": "r"}, headers=headers).json()["id"]
        group = client.post(f"{tenant}/groups", json={"name": "g"}, headers=headers).json()["id"]
        client.put(f"{tenant}/roles/{role}/assignments/{group}", headers=headers)

    client.delete(f"{BASE}/installation?purge=true", headers=headers)
    client.put(f"{BASE}/installation", json={}, headers=headers)

    left = client.get(f"{BASE}/roles", headers=headers).json()["items"]
    assert [r["name"] for r in left] == ["administrator"]  # identity's own, created again
    assert client.get(f"{BASE}/permissions", headers=headers).json()["items"] == []
    for path in ("roles", "permissions"):
        assert len(client.get(f"{other}/{path}", headers=headers).json()["items"]) == 1


def test_installing_identity_creates_its_admin_and_users_groups(client, auth):
    headers = auth(auth.READ, auth.ADMIN)

    def own():
        items = client.get(f"{BASE}/groups", headers=headers).json()["items"]
        return {g["name"]: g["id"] for g in items if g["module"] == "necsora-identity"}

    client.put(f"{BASE}/installation", json={}, headers=headers)
    first = own()
    assert sorted(first) == ["admin", "users"]
    client.put(f"{BASE}/installation", json={}, headers=headers)
    client.delete(f"{BASE}/installation", headers=headers)
    client.put(f"{BASE}/installation", json={}, headers=headers)
    assert own() == first


def test_purge_deletes_profiles_of_that_tenant_only(client, auth):
    headers = auth(auth.READ, auth.ADMIN)
    other = "/v1/tenants/other"
    for tenant in (BASE, other):
        role = client.post(f"{tenant}/roles", json={"name": "r"}, headers=headers).json()["id"]
        profile = client.post(f"{tenant}/profiles", json={"name": "p"}, headers=headers).json()
        path = f"{tenant}/profiles/{profile['id']}"
        client.put(f"{path}/roles/{role}", headers=headers)
        group = client.post(f"{tenant}/groups", json={"name": "g"}, headers=headers).json()["id"]
        client.put(f"{path}/assignments/{group}", headers=headers)

    assert client.delete(f"{BASE}/installation?purge=true", headers=headers).status_code == 204
    client.put(f"{BASE}/installation", json={}, headers=headers)

    assert client.get(f"{BASE}/profiles", headers=headers).json()["items"] == []
    assert len(client.get(f"{other}/profiles", headers=headers).json()["items"]) == 1


def test_purge_deletes_inheritance_relations(client, auth):
    headers = auth(auth.READ, auth.ADMIN)
    a, b = (
        client.post(f"{BASE}/groups", json={"name": n}, headers=headers).json()["id"] for n in "ab"
    )
    client.put(f"{BASE}/groups/{a}/inherited-groups/{b}", headers=headers)
    assert client.delete(f"{BASE}/installation?purge=true", headers=headers).status_code == 204


def test_purge_deletes_menus_of_that_tenant_only(client, auth):
    headers = auth(auth.READ, auth.ADMIN)
    other = "/v1/tenants/other"
    for tenant in (BASE, other):
        role = client.post(f"{tenant}/roles", json={"name": "r"}, headers=headers).json()["id"]
        items = f"{tenant}/menu-items"
        top = client.post(items, json={"description": "a"}, headers=headers).json()["id"]
        body = {"description": "b", "parentId": top}
        child = client.post(items, json=body, headers=headers).json()["id"]
        client.put(f"{items}/{child}/roles/{role}", headers=headers)

    assert client.delete(f"{BASE}/installation?purge=true", headers=headers).status_code == 204
    client.put(f"{BASE}/installation", json={}, headers=headers)

    left = client.get(f"{BASE}/menu-items", headers=headers).json()["items"]
    assert len(left) == 7 and all(i["predefined"] for i in left)  # the default menu, again
    assert len(client.get(f"{other}/menu-items", headers=headers).json()["items"]) == 2
