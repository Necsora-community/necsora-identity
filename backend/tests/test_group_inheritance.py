"""One group inheriting from another: members of the first are members of the second."""

import pytest
from test_groups import UNKNOWN, Make, T, groups_of, today
from test_roles import ISSUE, Roles

from necsora_identity import COMPONENT


@pytest.fixture
def headers(auth):
    return auth(auth.READ, auth.ADMIN)


@pytest.fixture
def make(client, headers):
    return Make(client, headers)


@pytest.fixture
def roles(client, headers, auth):
    return Roles(client, headers, auth(f"{COMPONENT}:setup"))


class Tree:
    """Groups by name, and the relations between them."""

    def __init__(self, client, headers, make):
        self.client, self.headers, self.make, self.ids = client, headers, make, {}

    def __getitem__(self, name):
        if name not in self.ids:
            self.ids[name] = self.make.group(name).json()["id"]
        return self.ids[name]

    def path(self, child, parent):
        return f"{T}/groups/{self[child]}/inherited-groups/{self[parent]}"

    def inherit(self, child, parent):
        return self.client.put(self.path(child, parent), headers=self.headers)

    def stop(self, child, parent):
        return self.client.delete(self.path(child, parent), headers=self.headers)

    def chain(self, *names):
        for child, parent in zip(names, names[1:], strict=False):
            assert self.inherit(child, parent).status_code == 200

    def members(self, name, **params):
        response = self.client.get(
            f"{T}/groups/{self[name]}/members", params=params, headers=self.headers
        )
        return response.json()

    def who(self, name):
        return {m["memberId"] for m in self.members(name)["items"]}

    def origins(self, name):
        items = self.members(name)["items"]
        return {m["memberId"]: (m["direct"], m["viaGroupIds"]) for m in items}

    def add(self, name, member):
        response = self.make.add(self[name], member)
        assert response.status_code == 200, response.text

    def remove(self, name, member):
        return self.make.remove(self[name], member)

    def expire(self, name, valid_from=-9, valid_to=-1):
        body = {"validFrom": today(valid_from), "validTo": today(valid_to)}
        response = self.client.patch(f"{T}/groups/{self[name]}", json=body, headers=self.headers)
        assert response.status_code == 200

    def names_of(self, member):
        items = groups_of(self.client, self.headers, member).json()["items"]
        return sorted(g["name"] for g in items)


@pytest.fixture
def tree(client, headers, make):
    return Tree(client, headers, make)


def test_inheritance_goes_one_way(tree, make):
    user = make.user()
    agent = make.agent(user)
    other = make.user("b@example.test")
    tree.add("A", user)  # before the relation
    response = tree.inherit("A", "B")
    assert response.status_code == 200
    assert (response.json()["groupId"], response.json()["inheritedGroupId"]) == (
        tree["A"],
        tree["B"],
    )
    assert tree.inherit("A", "B").json() == response.json()
    tree.add("A", agent)
    tree.add("B", other)
    assert tree.who("B") == {user, agent, other}
    assert tree.who("A") == {user, agent}
    assert tree.names_of(user) == ["A", "B"]
    assert tree.names_of(other) == ["B"]


def test_chains_and_several_parents(tree, make):
    user = make.user()
    tree.chain("A", "B", "C")
    tree.inherit("A", "D")
    tree.add("A", user)
    assert tree.names_of(user) == ["A", "B", "C", "D"]
    assert tree.who("C") == {user}


def test_self_and_cycles_are_rejected(tree):
    tree.chain("A", "B", "C")
    for child, parent in (("A", "A"), ("B", "A"), ("C", "A")):
        assert tree.inherit(child, parent).status_code == 409


def test_at_most_ten_levels(tree):
    tree.chain(*[f"g{i}" for i in range(11)])
    assert tree.inherit("g10", "extra").status_code == 409
    assert tree.inherit("below", "g0").status_code == 409
    tree.chain(*[f"low{i}" for i in range(6)])
    tree.chain(*[f"high{i}" for i in range(6)])
    assert tree.inherit("low5", "high0").status_code == 409  # 5 + 1 + 5
    assert tree.inherit("low4", "high0").status_code == 200  # 4 + 1 + 5


def test_unknown_and_foreign_groups(client, headers, tree, make):
    path = f"{T}/groups/{tree['A']}/inherited-groups/{UNKNOWN}"
    assert client.put(path, headers=headers).status_code == 404
    foreign = make.group("F", tenant="/v1/tenants/other").json()["id"]
    path = f"{T}/groups/{tree['A']}/inherited-groups/{foreign}"
    assert client.put(path, headers=headers).status_code == 404
    assert client.delete(path, headers=headers).status_code == 404


def test_lists_of_relations(client, headers, tree):
    tree.chain("A", "B")
    tree.inherit("A", "C")

    def listed(name, which, **params):
        return client.get(f"{T}/groups/{tree[name]}/{which}", params=params, headers=headers).json()

    first = listed("A", "inherited-groups", limit=1)
    rest = listed("A", "inherited-groups", cursor=first["nextCursor"])
    found = [r["inheritedGroupId"] for r in first["items"] + rest["items"]]
    assert found == sorted([tree["B"], tree["C"]])
    assert [r["groupId"] for r in listed("B", "inheriting-groups")["items"]] == [tree["A"]]


@pytest.mark.parametrize("invalid", ["A", "B"])
def test_nothing_passes_an_invalid_group(tree, make, invalid):
    user = make.user()
    tree.chain("A", "B", "C")
    tree.add("A", user)
    tree.expire(invalid)
    assert tree.who("C") == set()
    assert user in tree.who(invalid)  # it still lists what reaches it
    assert invalid not in tree.names_of(user)


def test_an_invalid_receiver_lists_but_counts_for_nobody(tree, make):
    user = make.user()
    tree.chain("A", "B", "C")
    tree.add("A", user)
    tree.expire("B", 1, 9)
    assert tree.who("B") == {user}
    assert tree.who("C") == set()
    assert tree.names_of(user) == ["A"]


def test_memberships_end_with_what_they_came_from(tree, make):
    user = make.user()
    tree.chain("A", "B")
    tree.inherit("C", "B")
    tree.add("A", user)
    tree.add("C", user)
    tree.remove("A", user)
    assert tree.who("B") == {user}  # by the other path
    tree.stop("C", "B")
    assert tree.stop("C", "B").status_code == 204
    assert tree.who("B") == set()


def test_origins(tree, make):
    direct, inherited = make.user(), make.user("b@example.test")
    tree.chain("A", "B", "C")
    tree.add("C", direct)
    tree.add("A", inherited)
    assert tree.origins("C") == {
        direct: (True, []),
        inherited: (False, [tree["A"]]),
    }
    groups = groups_of(tree.client, tree.headers, inherited).json()["items"]
    assert {g["name"]: (g["direct"], g["viaGroupIds"]) for g in groups} == {
        "A": (True, []),
        "B": (False, [tree["A"]]),
        "C": (False, [tree["A"]]),
    }


def test_a_member_appears_once_also_across_pages(tree, make):
    people = [make.user(f"u{i}@example.test") for i in range(3)]
    tree.chain("A", "B")
    for person in people:
        tree.add("A", person)
        tree.add("B", person)
    first = tree.members("B", limit=2)
    rest = tree.members("B", limit=2, cursor=first["nextCursor"])
    found = [m["memberId"] for m in first["items"] + rest["items"]]
    assert found == sorted(people) and rest["nextCursor"] is None
    assert all(m["direct"] and m["viaGroupIds"] == [tree["A"]] for m in first["items"])


def test_removing_direct_and_inherited_memberships(tree, make):
    user = make.user()
    tree.chain("A", "B")
    tree.add("A", user)
    response = tree.remove("B", user)
    assert response.status_code == 409 and tree["A"] in response.json()["detail"]
    tree.add("B", user)  # recorded as direct
    tree.stop("A", "B")
    assert tree.origins("B") == {user: (True, [])}
    tree.inherit("A", "B")
    assert tree.remove("B", user).status_code == 204
    assert tree.origins("B") == {user: (False, [tree["A"]])}


def test_inherited_members_get_roles_profiles_and_admin(client, headers, tree, make, roles):
    client.put(f"{T}/modules/billing/groups", json={"groups": []}, headers=roles.setup_headers)
    roles.set_up()
    clerk = roles.role("Clerk", ISSUE)
    user = make.user()
    tree.add("A", user)
    tree.inherit("A", "B")
    assert roles.allowed(user) is False
    roles.assign(clerk, tree["B"])
    assert roles.allowed(user) is True
    roles.unassign(clerk, tree["B"])
    profile = client.post(f"{T}/profiles", json={"name": "Office"}, headers=headers).json()["id"]
    client.put(f"{T}/profiles/{profile}/roles/{clerk}", headers=headers)
    client.put(f"{T}/profiles/{profile}/assignments/{tree['B']}", headers=headers)
    assert roles.allowed(user) is True
    client.delete(f"{T}/profiles/{profile}", headers=headers)
    listed = client.get(f"{T}/groups", params={"name": "admin"}, headers=headers).json()
    tree.ids["billing-admin"] = listed["items"][0]["id"]
    tree.inherit("A", "billing-admin")
    assert roles.allowed(user) is True


def test_an_inherited_admin_of_identity_can_administer(client, headers, tree, issuer):
    client.put(f"{T}/installation", json={}, headers=headers)
    user = client.post(
        f"{T}/users",
        json={"email": "a@example.test", "displayName": "Ada", "externalSubject": "idp|ada"},
        headers=headers,
    ).json()["id"]
    listed = client.get(f"{T}/groups", params={"name": "admin"}, headers=headers).json()
    tree.ids["admins"] = listed["items"][0]["id"]
    tree.add("Staff", user)
    own = issuer.headers("idp|ada", scopes=(), customer="customer-a")
    assert client.get(f"{T}/groups", headers=own).status_code == 403
    tree.inherit("Staff", "admins")
    assert client.get(f"{T}/groups", headers=own).status_code == 200


def test_deleting_a_group_drops_its_relations(client, headers, tree, make):
    user = make.user()
    tree.chain("A", "B", "C")
    tree.add("A", user)
    assert client.delete(f"{T}/groups/{tree['B']}", headers=headers).status_code == 204
    assert tree.who("C") == set()
    path = f"{T}/groups/{tree['A']}/inherited-groups"
    assert client.get(path, headers=headers).json()["items"] == []
