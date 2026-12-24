"""Groups of users and agents."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.exc import IntegrityError

from necsora_identity import groups

T = "/v1/tenants/fit-point"
UNKNOWN = "01ARZ3NDEKTSV4RRFFQ69G5FAV"


def today(offset: int = 0) -> str:
    return (datetime.now(UTC).date() + timedelta(days=offset)).isoformat()


@pytest.fixture
def headers(auth):
    return auth(auth.READ, auth.ADMIN)


class Make:
    def __init__(self, client, headers):
        self.client, self.headers = client, headers

    def user(self, email="ada@example.test", tenant=T):
        response = self.client.post(
            f"{tenant}/users", json={"email": email, "displayName": "Ada"}, headers=self.headers
        )
        return response.json()["id"]

    def agent(self, owner, name="bot"):
        response = self.client.post(
            f"{T}/agent-clients",
            json={"ownerUserId": owner, "name": name, "scopes": ["necsora-catalog:read"]},
            headers=self.headers,
        )
        return response.json()["id"]

    def group(self, name="Sales", tenant=T, **body):
        return self.client.post(
            f"{tenant}/groups", json={"name": name, **body}, headers=self.headers
        )

    def add(self, group, member, tenant=T):
        return self.client.put(f"{tenant}/groups/{group}/members/{member}", headers=self.headers)

    def remove(self, group, member):
        return self.client.delete(f"{T}/groups/{group}/members/{member}", headers=self.headers)

    def members(self, group):
        response = self.client.get(f"{T}/groups/{group}/members", headers=self.headers)
        return {m["memberId"]: m["memberType"] for m in response.json()["items"]}


@pytest.fixture
def make(client, headers):
    return Make(client, headers)


def test_create_and_read_a_group(client, headers, make):
    response = make.group()
    assert response.status_code == 201
    group = response.json()
    assert group["name"] == "Sales"
    assert group["validFrom"] == today() and group["validTo"] is None
    assert client.get(f"{T}/groups/{group['id']}", headers=headers).json() == group
    assert client.get(f"{T}/groups", headers=headers).json()["items"] == [group]


@pytest.mark.parametrize("name", ["", "x" * 101])
def test_name_length(make, name):
    assert make.group(name).status_code == 422


def test_names_are_unique_in_a_tenant_ignoring_case(make):
    assert make.group("Sales").status_code == 201
    assert make.group("sALES").status_code == 409
    assert make.group("Sales", tenant="/v1/tenants/other").status_code == 201


def test_end_cannot_precede_start(make):
    assert make.group(validFrom=today(), validTo=today(-1)).status_code == 422
    assert make.group(validTo=today(-1)).status_code == 422  # start defaults to today
    assert make.group(validFrom=today(), validTo=today()).status_code == 201


def test_list_filters_by_name_and_paginates(client, headers, make):
    for name in ("A", "B", "C"):
        make.group(name)
    found = client.get(f"{T}/groups", params={"name": "b"}, headers=headers).json()["items"]
    assert [g["name"] for g in found] == ["B"]
    first = client.get(f"{T}/groups", params={"limit": 2}, headers=headers).json()
    rest = client.get(
        f"{T}/groups", params={"limit": 2, "cursor": first["nextCursor"]}, headers=headers
    ).json()
    assert [g["name"] for g in first["items"] + rest["items"]] == ["A", "B", "C"]
    assert rest["nextCursor"] is None


def test_members_are_users_and_agents(make):
    group = make.group().json()["id"]
    user = make.user()
    agent = make.agent(user)
    added = make.add(group, user)
    assert added.status_code == 200
    assert added.json()["memberType"] == "user"
    assert make.add(group, agent).json()["memberType"] == "agent"
    assert make.add(group, user).json() == added.json()  # again: nothing changes
    assert make.members(group) == {user: "user", agent: "agent"}

    assert make.remove(group, user).status_code == 204
    assert make.remove(group, user).status_code == 204
    assert make.members(group) == {agent: "agent"}


def test_an_expired_group_still_manages_members(make):
    group = make.group(validFrom=today(-10), validTo=today(-1)).json()["id"]
    user = make.user()
    assert make.add(group, user).status_code == 200
    assert make.members(group) == {user: "user"}


def test_only_active_members_can_be_added(client, headers, make):
    group = make.group().json()["id"]
    user = make.user()
    agent = make.agent(user)
    client.post(f"{T}/agent-clients/{agent}/revocation", headers=headers)
    assert make.add(group, agent).status_code == 409
    client.post(f"{T}/users/{user}/deactivation", headers=headers)
    assert make.add(group, user).status_code == 409


def test_other_tenants_and_customers_do_not_exist(client, auth, make):
    group = make.group().json()["id"]
    user = make.user()
    stranger = make.user("bob@example.test", tenant="/v1/tenants/other")
    assert make.add(group, stranger).status_code == 404
    assert make.add(group, UNKNOWN).status_code == 404
    assert make.add(UNKNOWN, user).status_code == 404
    assert make.add(group, user, tenant="/v1/tenants/other").status_code == 404
    assert make.remove(group, stranger).status_code == 404
    other = auth(auth.READ, auth.ADMIN, customer="customer-b")
    for path in (f"{T}/groups/{group}", f"{T}/groups/{group}/members"):
        assert client.get(path, headers=other).status_code == 404


def test_read_scope_cannot_change(client, auth, make):
    group = make.group().json()["id"]
    user = make.user()
    reader = auth(auth.READ)
    assert client.post(f"{T}/groups", json={"name": "X"}, headers=reader).status_code == 403
    assert client.put(f"{T}/groups/{group}/members/{user}", headers=reader).status_code == 403
    assert client.delete(f"{T}/groups/{group}/members/{user}", headers=reader).status_code == 403
    assert client.get(f"{T}/groups", headers=reader).status_code == 200


def test_deactivation_removes_the_person_and_their_agents(client, headers, make):
    groups = [make.group(name).json()["id"] for name in ("A", "B")]
    user = make.user()
    agent = make.agent(user)
    for group in groups:
        make.add(group, user)
        make.add(group, agent)
    client.post(f"{T}/users/{user}/deactivation", headers=headers)
    assert [make.members(group) for group in groups] == [{}, {}]


def test_revocation_removes_the_agent(client, headers, make):
    group = make.group().json()["id"]
    user = make.user()
    agent = make.agent(user)
    make.add(group, user)
    make.add(group, agent)
    client.post(f"{T}/agent-clients/{agent}/revocation", headers=headers)
    assert make.members(group) == {user: "user"}


def groups_of(client, headers, member, **params):
    return client.get(f"{T}/members/{member}/groups", params=params, headers=headers)


def test_groups_of_a_user_and_of_an_agent(client, headers, make):
    user = make.user()
    agent = make.agent(user)
    for name in ("A", "B"):
        make.add(make.group(name).json()["id"], user)
    assert [g["name"] for g in groups_of(client, headers, user).json()["items"]] == ["A", "B"]
    assert groups_of(client, headers, agent).json() == {"items": [], "nextCursor": None}
    first = groups_of(client, headers, user, limit=1).json()
    rest = groups_of(client, headers, user, limit=1, cursor=first["nextCursor"]).json()
    assert [g["name"] for g in first["items"] + rest["items"]] == ["A", "B"]


def test_only_groups_valid_today_are_reported(client, headers, make):
    user = make.user()
    for name, start, end in (
        ("expired", -10, -1),
        ("future", 1, 10),
        ("today", 0, 0),
        ("running", -1, 1),
    ):
        group = make.group(name, validFrom=today(start), validTo=today(end)).json()["id"]
        make.add(group, user)
    names = [g["name"] for g in groups_of(client, headers, user).json()["items"]]
    assert names == ["today", "running"]


def test_groups_of_an_unknown_member(client, auth, headers, make):
    user = make.user()
    assert groups_of(client, headers, UNKNOWN).status_code == 404
    elsewhere = client.get(f"/v1/tenants/other/members/{user}/groups", headers=headers)
    assert elsewhere.status_code == 404


def update(client, headers, group, **body):
    return client.patch(f"{T}/groups/{group}", json=body, headers=headers)


def test_renaming_keeps_members(client, headers, make):
    group = make.group("Sales").json()
    user = make.user()
    make.add(group["id"], user)
    response = update(client, headers, group["id"], name="Marketing")
    assert response.status_code == 200
    assert response.json() == {**group, "name": "Marketing"}
    assert make.members(group["id"]) == {user: "user"}
    assert make.group("sales").status_code == 201  # the old name is free again


def test_rename_to_a_used_name(client, headers, make):
    make.group("Sales")
    other = make.group("Marketing").json()["id"]
    assert update(client, headers, other, name="SALES").status_code == 409
    assert update(client, headers, other, name="MARKETING").json()["name"] == "MARKETING"


def test_validity_can_change(client, headers, make):
    group = make.group(validTo=today(5)).json()["id"]
    assert update(client, headers, group, validFrom=today(-5)).json()["validFrom"] == today(-5)
    assert update(client, headers, group, validTo=None).json()["validTo"] is None
    assert update(client, headers, group, validTo=today(-6)).status_code == 422
    update(client, headers, group, validTo=today(1))
    assert update(client, headers, group, validFrom=today(2)).status_code == 422
    assert update(client, headers, group, name=None).status_code == 422
    assert update(client, headers, group, validFrom=None).status_code == 422
    unchanged = client.get(f"{T}/groups/{group}", headers=headers).json()
    assert (unchanged["validFrom"], unchanged["validTo"]) == (today(-5), today(1))


def test_deleting_a_group_leaves_its_members(client, headers, make):
    group = make.group().json()["id"]
    user = make.user()
    agent = make.agent(user)
    make.add(group, user)
    make.add(group, agent)
    assert client.delete(f"{T}/groups/{group}", headers=headers).status_code == 204
    assert client.delete(f"{T}/groups/{group}", headers=headers).status_code == 404
    assert client.get(f"{T}/groups/{group}", headers=headers).status_code == 404
    assert groups_of(client, headers, user).json()["items"] == []
    assert client.get(f"{T}/users/{user}", headers=headers).json()["status"] == "active"
    assert client.get(f"{T}/agent-clients/{agent}", headers=headers).json()["status"] == "active"


def test_read_scope_cannot_rename_or_delete(client, auth, make):
    group = make.group().json()["id"]
    reader = auth(auth.READ)
    assert update(client, reader, group, name="X").status_code == 403
    assert client.delete(f"{T}/groups/{group}", headers=reader).status_code == 403


def test_group_deleted_while_adding_a_member(client, headers, make, monkeypatch):
    """PostgreSQL rejects the membership as soon as it is written, before the commit."""
    group = make.group().json()["id"]
    user = make.user()

    def deleted_meanwhile(*args, **kwargs):
        client.delete(f"{T}/groups/{group}", headers=headers)
        raise IntegrityError("insert into group_members", {}, Exception("foreign key"))

    monkeypatch.setattr(groups, "add_member", deleted_meanwhile)
    assert make.add(group, user).status_code == 404
