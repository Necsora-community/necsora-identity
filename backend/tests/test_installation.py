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


def test_installing_needs_the_admin_scope(client, auth):
    response = client.delete(f"{BASE}/installation", headers=auth(auth.READ))
    assert response.status_code == 403
