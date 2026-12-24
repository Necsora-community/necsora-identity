"""Profiles: named sets of roles, valid between two days."""

import pytest
from test_groups import UNKNOWN, Make, T, today
from test_roles import INVOICES, ISSUE, Roles

from necsora_identity import COMPONENT


@pytest.fixture
def headers(auth):
    return auth(auth.READ, auth.ADMIN)


@pytest.fixture
def make(client, headers):
    return Make(client, headers)


@pytest.fixture
def roles(client, headers, auth):
    set_up = Roles(client, headers, auth(f"{COMPONENT}:setup"))
    set_up.set_up()
    return set_up


class Profiles:
    def __init__(self, client, headers):
        self.client, self.headers = client, headers

    def create(self, name="Office", **body):
        return self.client.post(f"{T}/profiles", json={"name": name, **body}, headers=self.headers)

    def profile(self, *role_ids, name="Office", **body):
        response = self.create(name, **body)
        assert response.status_code == 201, response.text
        profile = response.json()["id"]
        for role in role_ids:
            assert self.add_role(profile, role).status_code == 200
        return profile

    def get(self, profile):
        return self.client.get(f"{T}/profiles/{profile}", headers=self.headers)

    def update(self, profile, **body):
        return self.client.patch(f"{T}/profiles/{profile}", json=body, headers=self.headers)

    def delete(self, profile):
        return self.client.delete(f"{T}/profiles/{profile}", headers=self.headers)

    def add_role(self, profile, role):
        return self.client.put(f"{T}/profiles/{profile}/roles/{role}", headers=self.headers)

    def remove_role(self, profile, role):
        return self.client.delete(f"{T}/profiles/{profile}/roles/{role}", headers=self.headers)

    def assign(self, profile, subject):
        path = f"{T}/profiles/{profile}/assignments/{subject}"
        return self.client.put(path, headers=self.headers)

    def unassign(self, profile, subject):
        path = f"{T}/profiles/{profile}/assignments/{subject}"
        return self.client.delete(path, headers=self.headers)

    def assigned(self, profile):
        path = f"{T}/profiles/{profile}/assignments"
        items = self.client.get(path, headers=self.headers).json()["items"]
        return {a["subjectId"]: a["subjectType"] for a in items}


@pytest.fixture
def profiles(client, headers):
    return Profiles(client, headers)


@pytest.fixture
def pair(roles):
    """Two roles, one for each permission of billing."""
    return roles.role("Issuer", ISSUE), roles.role("Reader", INVOICES)


def test_create_and_read(client, headers, profiles):
    response = profiles.create()
    assert response.status_code == 201
    profile = response.json()
    assert (profile["validFrom"], profile["validTo"], profile["roleIds"]) == (today(), None, [])
    assert profiles.get(profile["id"]).json() == profile
    found = client.get(f"{T}/profiles", params={"name": "OFFICE"}, headers=headers).json()
    assert found["items"] == [profile]


def test_invalid_profiles(profiles):
    assert profiles.create("").status_code == 422
    assert profiles.create("x" * 101).status_code == 422
    assert profiles.create(validFrom=today(), validTo=today(-1)).status_code == 422
    assert profiles.create("Office").status_code == 201
    assert profiles.create("OFFICE").status_code == 409


def test_assigning_a_profile_gives_all_its_roles(roles, profiles, make, pair):
    profile = profiles.profile(*pair)
    assert profiles.add_role(profile, pair[0]).status_code == 200
    assert profiles.get(profile).json()["roleIds"] == sorted(pair)
    user = make.user()
    agent = make.agent(user)
    group = make.group().json()["id"]
    member = make.user("b@example.test")
    make.add(group, member)
    for subject in (user, agent, group, user):
        assert profiles.assign(profile, subject).status_code == 200
    assert profiles.assigned(profile) == {user: "user", agent: "agent", group: "group"}
    for who in (user, member):
        assert roles.allowed(who) and roles.allowed(who, INVOICES)
    assert roles.allowed(agent) is False  # its scopes do not include billing
    source = roles.permissions_of(member).json()["items"][0]["sources"]
    assert source == [{"roleId": pair[1], "via": "group", "groupId": group, "profileId": profile}]
    assert profiles.unassign(profile, user).status_code == 204
    assert profiles.unassign(profile, user).status_code == 204
    assert roles.allowed(user) is False


@pytest.mark.parametrize("start,end,valid", [(-9, -1, False), (1, 9, False), (0, 0, True)])
def test_validity(roles, profiles, make, pair, start, end, valid):
    profile = profiles.profile(*pair, validFrom=today(start), validTo=today(end))
    user = make.user()
    profiles.assign(profile, user)
    assert roles.allowed(user) is valid
    roles.assign(pair[0], user)
    assert roles.allowed(user) is True  # also assigned directly


def test_who_cannot_be_assigned(client, headers, profiles, make):
    profile = profiles.profile()
    user = make.user()
    client.post(f"{T}/users/{user}/deactivation", headers=headers)
    assert profiles.assign(profile, user).status_code == 409
    assert profiles.assign(profile, UNKNOWN).status_code == 404
    assert profiles.assign(UNKNOWN, user).status_code == 404
    assert profiles.add_role(profile, UNKNOWN).status_code == 404
    other = client.get(f"/v1/tenants/other/profiles/{profile}", headers=headers)
    assert other.status_code == 404


def test_deactivation_revocation_and_group_deletion(client, headers, profiles, make):
    profile = profiles.profile()
    user, other = make.user(), make.user("b@example.test")
    agent = make.agent(other)
    group = make.group().json()["id"]
    for subject in (user, agent, group):
        profiles.assign(profile, subject)
    client.post(f"{T}/users/{user}/deactivation", headers=headers)
    client.post(f"{T}/agent-clients/{agent}/revocation", headers=headers)
    client.delete(f"{T}/groups/{group}", headers=headers)
    assert profiles.assigned(profile) == {}


def test_changes_apply_from_the_next_check(roles, profiles, make, pair):
    profile = profiles.profile(pair[0])
    user = make.user()
    profiles.assign(profile, user)
    assert roles.allowed(user, INVOICES) is False
    profiles.add_role(profile, pair[1])
    assert roles.allowed(user, INVOICES) is True
    roles.assign(pair[0], user)
    assert profiles.remove_role(profile, pair[0]).status_code == 204
    assert profiles.remove_role(profile, pair[0]).status_code == 204
    assert roles.allowed(user) is True  # still direct
    profiles.update(profile, validTo=today(-1), validFrom=today(-2))
    assert roles.allowed(user, INVOICES) is False


def test_update_and_delete(roles, profiles, make, pair):
    profile = profiles.profile(*pair)
    profiles.create("Other")
    assert profiles.update(profile, name="other").status_code == 409
    assert profiles.update(profile, name="Desk", validTo=today(3)).json()["name"] == "Desk"
    assert profiles.update(profile, validTo=None).json()["validTo"] is None
    assert profiles.update(profile, validTo=today(-1)).status_code == 422
    assert profiles.update(profile, name=None).status_code == 422
    user = make.user()
    profiles.assign(profile, user)
    assert profiles.delete(profile).status_code == 204
    assert profiles.delete(profile).status_code == 404
    assert roles.allowed(user) is False
    assert roles.get(pair[0])["name"] == "Issuer"


def test_a_deleted_role_leaves_every_profile(roles, profiles, pair):
    profile = profiles.profile(*pair)
    assert roles.delete(pair[0]).status_code == 204
    assert profiles.get(profile).json()["roleIds"] == [pair[1]]


def test_identity_admin_members_manage_profiles(client, headers, issuer, make):
    client.put(f"{T}/installation", json={}, headers=headers)
    user = client.post(
        f"{T}/users",
        json={"email": "a@example.test", "displayName": "Ada", "externalSubject": "idp|ada"},
        headers=headers,
    ).json()["id"]
    groups = client.get(f"{T}/groups", params={"name": "admin"}, headers=headers).json()
    make.add(groups["items"][0]["id"], user)
    own = issuer.headers("idp|ada", scopes=(), customer="customer-a")
    assert client.post(f"{T}/profiles", json={"name": "x"}, headers=own).status_code == 201
