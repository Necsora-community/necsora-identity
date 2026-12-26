"""Menu items of a tenant, and the menu each user or agent sees through their roles."""

import pytest
from test_groups import UNKNOWN, Make, T, today
from test_profiles import Profiles
from test_roles import Roles

from necsora_identity import COMPONENT, menus


@pytest.fixture
def headers(auth):
    return auth(auth.READ, auth.ADMIN)


@pytest.fixture
def make(client, headers):
    return Make(client, headers)


@pytest.fixture
def roles(client, headers, auth):
    return Roles(client, headers, auth(f"{COMPONENT}:setup"))


class Menu:
    def __init__(self, client, headers):
        self.client, self.headers = client, headers

    def create(self, description="Sales", **body):
        body = {"description": description, **body}
        return self.client.post(f"{T}/menu-items", json=body, headers=self.headers)

    def item(self, description="Sales", **body):
        response = self.create(description, **body)
        assert response.status_code == 201, response.text
        return response.json()["id"]

    def get(self, item):
        return self.client.get(f"{T}/menu-items/{item}", headers=self.headers)

    def tree(self):
        return self.client.get(f"{T}/menu-items", headers=self.headers).json()["items"]

    def names(self):
        return [i["description"] for i in self.tree()]

    def update(self, item, **body):
        return self.client.patch(f"{T}/menu-items/{item}", json=body, headers=self.headers)

    def delete(self, item):
        return self.client.delete(f"{T}/menu-items/{item}", headers=self.headers)

    def add_role(self, item, role):
        return self.client.put(f"{T}/menu-items/{item}/roles/{role}", headers=self.headers)

    def remove_role(self, item, role):
        return self.client.delete(f"{T}/menu-items/{item}/roles/{role}", headers=self.headers)

    def of(self, subject):
        return self.client.get(f"{T}/subjects/{subject}/menu", headers=self.headers)

    def seen(self, subject):
        response = self.of(subject)
        assert response.status_code == 200, response.text
        return [i["description"] for i in response.json()["items"]]


@pytest.fixture
def menu(client, headers):
    return Menu(client, headers)


# ---- The tree -----------------------------------------------------------------------------


def test_create_and_read(menu):
    response = menu.create("Sales", notes="for the office")
    assert response.status_code == 201
    top = response.json()
    assert (top["parentId"], top["notes"], top["url"], top["position"], top["roleIds"]) == (
        None,
        "for the office",
        None,
        0,
        [],
    )
    child = menu.create("Invoices", parentId=top["id"], url="/invoices").json()
    assert child["parentId"] == top["id"] and child["url"] == "/invoices"
    assert menu.get(child["id"]).json() == child
    assert menu.tree() == [top, child]


@pytest.mark.parametrize(
    "body",
    [
        {"description": ""},
        {"description": "   "},
        {"description": "x" * 201},
        {"notes": "x" * 2001},
        {"position": -1},
        {"position": 1000001},
    ],
)
def test_invalid_fields(menu, body):
    assert menu.create(**{"description": "Sales", **body}).status_code == 422


@pytest.mark.parametrize("url", ["/", "/invoices?new=1", "http://a.test/x", "https://a.test"])
def test_accepted_urls(menu, url):
    assert menu.create(url=url).status_code == 201


@pytest.mark.parametrize(
    "url",
    [
        "javascript:alert(1)",
        "data:text/html,x",
        "//evil.test",
        "/\\evil.test",
        "invoices",
        "https://",
        "/a b",
        "/a\n",
        "",
        "/" + "x" * 2000,
    ],
)
def test_refused_urls(menu, url):
    assert menu.create(url=url).status_code == 422
    item = menu.item()
    assert menu.update(item, url=url).status_code == 422


def test_order(menu):
    b = menu.item("b")
    a = menu.item("a", position=0)  # same position as b: by id
    menu.item("b1", parentId=b)
    c = menu.item("c")
    assert menu.get(c).json()["position"] == 1
    assert menu.names() == ["b", "b1", "a", "c"]
    menu.update(a, position=7)
    assert menu.names() == ["b", "b1", "c", "a"]


def test_update_changes_only_what_is_sent(menu):
    top = menu.item("top")
    item = menu.item("a", parentId=top, notes="n", url="/a", position=3)
    changed = menu.update(item, description="b").json()
    assert (changed["parentId"], changed["notes"], changed["url"], changed["position"]) == (
        top,
        "n",
        "/a",
        3,
    )
    cleared = menu.update(item, parentId=None, notes=None, url=None).json()
    assert (cleared["parentId"], cleared["notes"], cleared["url"]) == (None, None, None)
    assert menu.update(item, description=None).status_code == 422
    assert menu.update(item, position=None).status_code == 422


def test_no_cycles(menu):
    a = menu.item("a")
    b = menu.item("b", parentId=a)
    c = menu.item("c", parentId=b)
    for parent in (a, b, c):
        assert menu.update(a, parentId=parent).status_code == 409
    assert menu.names() == ["a", "b", "c"]


def test_at_most_ten_levels(menu):
    chain = [menu.item("1")]
    for level in range(2, 11):
        chain.append(menu.item(str(level), parentId=chain[-1]))
    assert menu.create("11", parentId=chain[-1]).status_code == 409
    other = menu.item("x")
    menu.item("y", parentId=other)
    assert menu.update(other, parentId=chain[8]).status_code == 409  # y would be level 11
    assert menu.update(other, parentId=chain[7]).status_code == 200


def test_delete(menu):
    top = menu.item("top")
    child = menu.item("child", parentId=top)
    assert menu.delete(top).status_code == 409
    assert menu.delete(child).status_code == 204
    assert menu.delete(child).status_code == 404
    assert menu.delete(top).status_code == 204
    assert menu.tree() == []


def test_limit_of_items(menu, monkeypatch):
    monkeypatch.setattr(menus, "MAX_ITEMS", 2)
    menu.item()
    menu.item()
    assert menu.create().status_code == 409


def test_other_tenants_and_customers(client, headers, auth, menu):
    item = menu.item()
    other = "/v1/tenants/other/menu-items"
    assert client.get(f"{other}/{item}", headers=headers).status_code == 404
    body = {"description": "x", "parentId": item}
    assert client.post(other, json=body, headers=headers).status_code == 404
    stranger = auth(auth.READ, auth.ADMIN, customer="other")
    assert client.get(f"{T}/menu-items/{item}", headers=stranger).status_code == 404
    assert client.get(f"{T}/menu-items", headers=stranger).json()["items"] == []
    assert menu.create(parentId=UNKNOWN).status_code == 404


def test_read_scope_cannot_change(client, auth, menu):
    item = menu.item()
    reader = auth(auth.READ)
    assert client.get(f"{T}/menu-items", headers=reader).status_code == 200
    body = {"description": "x"}
    assert client.post(f"{T}/menu-items", json=body, headers=reader).status_code == 403
    assert client.delete(f"{T}/menu-items/{item}", headers=reader).status_code == 403


def test_identity_admin_members_manage_menus(client, headers, issuer, make):
    client.put(f"{T}/installation", json={}, headers=headers)
    user = client.post(
        f"{T}/users",
        json={"email": "a@example.test", "displayName": "Ada", "externalSubject": "idp|ada"},
        headers=headers,
    ).json()["id"]
    groups = client.get(f"{T}/groups", headers=headers).json()["items"]
    admins = next(g["id"] for g in groups if g["name"] == "admin")
    make.add(admins, user)
    own = issuer.headers("idp|ada", scopes=(), customer="customer-a")
    created = client.post(f"{T}/menu-items", json={"description": "x"}, headers=own)
    assert created.status_code == 201, created.text


# ---- The menu of a subject ----------------------------------------------------------------


@pytest.fixture
def two(menu, roles):
    """Two items, each with its own role."""
    first, second = roles.role("First"), roles.role("Second")
    a, b = menu.item("a", url="/a", notes="secret"), menu.item("b", url="/b")
    assert menu.add_role(a, first).status_code == 200
    assert menu.add_role(a, first).json()["roleIds"] == [first]
    menu.add_role(b, second)
    return a, b, first, second


def test_only_the_items_of_held_roles(menu, roles, make, two):
    _, _, first, _ = two
    user = make.user()
    agent = make.agent(user)  # its scopes do not matter
    assert menu.seen(user) == [] and menu.seen(agent) == []
    for subject in (user, agent):
        roles.assign(first, subject)
        assert menu.seen(subject) == ["a"]
    entry = menu.of(user).json()["items"][0]
    assert entry == {
        "id": two[0],
        "parentId": None,
        "description": "a",
        "url": "/a",
        "position": 0,
        "accessible": True,
    }
    roles.unassign(first, user)
    assert menu.seen(user) == []


def test_roles_through_groups_inheritance_and_profiles(client, headers, menu, roles, make, two):
    _, _, first, second = two
    user = make.user()
    group = make.group("g").json()["id"]
    parent = make.group("p").json()["id"]
    make.add(group, user)
    roles.assign(first, parent)
    assert menu.seen(user) == []
    client.put(f"{T}/groups/{group}/inherited-groups/{parent}", headers=headers)
    assert menu.seen(user) == ["a"]
    profiles = Profiles(client, headers)
    profile = profiles.profile(second)
    profiles.assign(profile, group)
    assert menu.seen(user) == ["a", "b"]
    profiles.update(profile, validFrom=today(-2), validTo=today(-1))
    assert menu.seen(user) == ["a"]
    client.patch(
        f"{T}/groups/{group}",
        json={"validFrom": today(-2), "validTo": today(-1)},
        headers=headers,
    )
    assert menu.seen(user) == []


def test_any_one_role_is_enough(menu, roles, make, two):
    a, _, _, second = two
    menu.add_role(a, second)
    user = make.user()
    roles.assign(second, user)
    assert menu.seen(user) == ["a", "b"]


def test_ancestors_are_shown_without_url(menu, roles, make):
    role = roles.role("Deep")
    top = menu.item("top", url="/top", notes="n")
    middle = menu.item("middle", parentId=top, url="/middle")
    leaf = menu.item("leaf", parentId=middle, url="/leaf")
    menu.item("sibling", parentId=middle)
    menu.add_role(leaf, role)
    user = make.user()
    roles.assign(role, user)
    items = menu.of(user).json()["items"]
    assert [(i["description"], i["url"], i["accessible"]) for i in items] == [
        ("top", None, False),
        ("middle", None, False),
        ("leaf", "/leaf", True),
    ]


def test_admin_membership_alone_adds_nothing(menu, roles, make, two):
    """Of another module: identity's admin group holds the role of the default menu."""
    path = f"{T}/modules/billing/groups"
    body = {"groups": []}
    response = menu.client.put(path, json=body, headers=roles.setup_headers)
    user = make.user()
    make.add(next(g["id"] for g in response.json()["items"] if g["name"] == "admin"), user)
    assert menu.seen(user) == []


def test_who_has_no_menu(client, headers, menu, roles, make, two):
    _, _, first, _ = two
    user, owner = make.user(), make.user("b@example.test")
    agent = make.agent(owner)
    group = make.group().json()["id"]
    for subject in (user, agent):
        roles.assign(first, subject)
    client.post(f"{T}/users/{user}/deactivation", headers=headers)
    client.post(f"{T}/agent-clients/{agent}/revocation", headers=headers)
    assert menu.seen(user) == [] and menu.seen(agent) == []
    assert menu.of(group).status_code == 404
    assert menu.of(UNKNOWN).status_code == 404


def test_role_of_another_tenant(client, headers, menu):
    item = menu.item()
    foreign = client.post("/v1/tenants/other/roles", json={"name": "r"}, headers=headers).json()
    assert menu.add_role(item, foreign["id"]).status_code == 404
    assert menu.add_role(UNKNOWN, foreign["id"]).status_code == 404


# ---- Changing who sees an item ------------------------------------------------------------


def test_removing_a_role(menu, roles, make, two):
    a, _, first, second = two
    old, new = make.user(), make.user("b@example.test")
    roles.assign(first, old)
    roles.assign(second, new)
    assert menu.remove_role(a, first).status_code == 204
    assert menu.remove_role(a, first).status_code == 204
    assert menu.seen(old) == [] and menu.seen(new) == ["b"]
    menu.add_role(a, second)
    assert menu.seen(new) == ["a", "b"]


def test_deleted_role_leaves_the_items(menu, roles, two):
    a, _, first, _ = two
    assert roles.delete(first).status_code == 204
    assert menu.get(a).json()["roleIds"] == []


def test_deleting_an_item_with_roles(menu, two):
    assert menu.delete(two[0]).status_code == 204
    assert menu.names() == ["b"]


def test_withdrawn_predefined_role_stays(menu, roles, make):
    set_up = roles.set_up(roles=[("Clerk", ["issue-invoice"])])
    role = set_up.json()["roles"][0]["id"]
    item = menu.item()
    menu.add_role(item, role)
    user = make.user()
    roles.assign(role, user)
    roles.remove_module()
    assert menu.get(item).json()["roleIds"] == [role]
    assert menu.seen(user) == ["Sales"]
