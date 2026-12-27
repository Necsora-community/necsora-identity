"""The menu `admin` that installing identity gives a tenant, and its administrator role."""

import pytest
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from test_events import published_events, wait_until
from test_groups import T
from test_menus import Menu

from necsora_identity import COMPONENT
from necsora_identity.models import MenuItem, MenuItemRole, Role, RoleAssignment

NAMES = ["admin", "users", "agents", "groups", "roles", "profiles", "menu"]
URLS = [None, *(f"/admin/{name}" for name in NAMES[1:])]


@pytest.fixture
def headers(auth):
    return auth(auth.READ, auth.ADMIN)


@pytest.fixture
def menu(client, headers):
    return Menu(client, headers)


def install(client, headers):
    assert client.put(f"{T}/installation", json={}, headers=headers).status_code == 200


def reinstall(client, headers):
    assert client.delete(f"{T}/installation", headers=headers).status_code == 204
    install(client, headers)


@pytest.fixture
def installed(client, headers):
    install(client, headers)


def administrator(client, headers):
    params = {"module": COMPONENT}
    (role,) = client.get(f"{T}/roles", params=params, headers=headers).json()["items"]
    return role


def admin_group(client, headers):
    groups = client.get(f"{T}/groups", params={"name": "admin"}, headers=headers).json()["items"]
    (group,) = [g for g in groups if g["module"] == COMPONENT]
    return group["id"]


def assigned(client, headers, role):
    response = client.get(f"{T}/roles/{role}/assignments", headers=headers)
    return {a["subjectId"] for a in response.json()["items"]}


def user(client, headers, email="ada@example.test"):
    body = {"email": email, "displayName": "Ada"}
    return client.post(f"{T}/users", json=body, headers=headers).json()["id"]


def by_name(menu):
    return {i["description"]: i for i in menu.tree()}


def test_installing_creates_the_admin_menu(installed, menu):
    items = menu.tree()
    assert [i["description"] for i in items] == NAMES
    assert [i["url"] for i in items] == URLS
    top = items[0]
    assert top["parentId"] is None
    assert [(i["parentId"], i["position"]) for i in items[1:]] == [(top["id"], n) for n in range(6)]
    assert all(i["predefined"] for i in items)


def test_the_administrator_role(installed, client, headers, menu):
    role = administrator(client, headers)
    assert (role["name"], role["permissions"]) == ("administrator", [])
    assert assigned(client, headers, role["id"]) == {admin_group(client, headers)}
    assert all(i["roleIds"] == [role["id"]] for i in menu.tree())
    path = f"{T}/roles/{role['id']}"
    assert client.patch(path, json={"name": "boss"}, headers=headers).status_code == 409
    assert client.delete(path, headers=headers).status_code == 409


def test_who_sees_the_admin_menu(installed, client, headers, menu):
    member = user(client, headers)
    given = user(client, headers, "b@example.test")
    other = user(client, headers, "c@example.test")
    client.put(f"{T}/groups/{admin_group(client, headers)}/members/{member}", headers=headers)
    role = administrator(client, headers)["id"]
    client.put(f"{T}/roles/{role}/assignments/{given}", headers=headers)
    assert menu.seen(member) == NAMES
    assert menu.seen(given) == NAMES
    assert menu.seen(other) == []


@pytest.mark.parametrize(
    "change", [{"description": "boss"}, {"url": "/x"}, {"url": None}, {"parentId": None}]
)
def test_default_items_are_protected(installed, menu, change):
    item = by_name(menu)["users"]
    assert menu.update(item["id"], **change).status_code == 409
    assert by_name(menu)["users"] == item


def test_default_items_keep_their_role(installed, client, headers, menu):
    item = by_name(menu)["users"]
    other = client.post(f"{T}/roles", json={"name": "Clerk"}, headers=headers).json()["id"]
    assert menu.add_role(item["id"], other).status_code == 409
    assert menu.remove_role(item["id"], item["roleIds"][0]).status_code == 409
    assert menu.delete(item["id"]).status_code == 409
    assert by_name(menu)["users"] == item


def test_notes_and_position_of_default_items_can_change(installed, menu):
    item = by_name(menu)["users"]
    response = menu.update(item["id"], notes="ours", position=9, url=item["url"])
    assert response.status_code == 200
    assert (response.json()["notes"], response.json()["position"]) == ("ours", 9)


def test_own_item_under_admin(installed, client, headers, menu):
    created = menu.create("Billing", parentId=by_name(menu)["admin"]["id"], url="/billing")
    assert created.status_code == 201
    assert created.json()["predefined"] is False
    role = client.post(f"{T}/roles", json={"name": "Clerk"}, headers=headers).json()["id"]
    assert menu.add_role(created.json()["id"], role).status_code == 200
    person = user(client, headers)
    client.put(f"{T}/roles/{role}/assignments/{person}", headers=headers)
    items = menu.of(person).json()["items"]
    assert [(i["description"], i["accessible"]) for i in items] == [
        ("admin", False),
        ("Billing", True),
    ]


# ---- Setting up again ---------------------------------------------------------------------


def test_reinstalling_duplicates_nothing_and_keeps_changes(installed, client, headers, menu):
    own = menu.item("Billing", parentId=by_name(menu)["admin"]["id"])
    menu.update(by_name(menu)["users"]["id"], notes="ours", position=9)
    before = menu.tree()
    role = administrator(client, headers)
    reinstall(client, headers)
    assert menu.tree() == before
    assert own in [i["id"] for i in menu.tree()]
    assert administrator(client, headers) == role


def test_reinstalling_restores_altered_default_items(installed, client, headers, menu):
    before = menu.tree()
    top, users, agents = before[:3]
    with Session(client.app.state.engine) as session, session.begin():
        item = session.scalar(select(MenuItem).where(MenuItem.id == users["id"]))
        item.description, item.url, item.id_menu_items_parent = "old", "/old", None
        session.execute(delete(MenuItemRole).where(MenuItemRole.menu_item_id == agents["id"]))

    def updated():
        events = published_events(client)
        return [e["subject"] for e in events if e["type"].endswith("menu-item.updated")]

    reinstall(client, headers)
    assert menu.tree() == before
    assert wait_until(lambda: len(updated()) == 2)
    assert updated() == [users["id"], agents["id"]]


def test_reinstalling_gives_the_role_back_to_the_admin_group(installed, client, headers):
    role = administrator(client, headers)["id"]
    group = admin_group(client, headers)
    client.delete(f"{T}/roles/{role}/assignments/{group}", headers=headers)
    reinstall(client, headers)
    assert assigned(client, headers, role) == {group}


def test_own_item_called_admin_is_left_alone(client, headers, menu):
    own = menu.item("admin", url="/mine")
    install(client, headers)
    tops = [i for i in menu.tree() if i["parentId"] is None]
    assert [(i["description"], i["predefined"]) for i in tops] == [
        ("admin", False),
        ("admin", True),
    ]
    assert tops[0]["id"] == own and tops[0]["url"] == "/mine" and tops[0]["roleIds"] == []


def forget_default_menu(client):
    """Leave the tenant as installing it before this feature did."""
    with Session(client.app.state.engine) as session, session.begin():
        for model in (MenuItemRole, RoleAssignment):
            session.execute(delete(model))
        session.execute(delete(MenuItem).where(MenuItem.parent_id.is_not(None)))
        session.execute(delete(MenuItem))
        session.execute(delete(Role).where(Role.module == COMPONENT))


def test_a_tenant_set_up_before_gets_the_menu(installed, client, headers, menu):
    forget_default_menu(client)
    assert menu.tree() == []
    reinstall(client, headers)
    assert menu.names() == NAMES


def test_a_full_tenant_still_gets_the_menu(installed, client, headers, menu):
    forget_default_menu(client)
    first = menu.item("own")
    with Session(client.app.state.engine) as session, session.begin():
        model = session.scalar(select(MenuItem).where(MenuItem.id == first))
        session.add_all(
            MenuItem(
                id=f"{n:026}",
                customer_id=model.customer_id,
                tenant_id=model.tenant_id,
                description="own",
                position=n,
                created_at=model.created_at,
            )
            for n in range(999)
        )
    reinstall(client, headers)
    assert len(menu.tree()) == 1007
    assert menu.create("one more").status_code == 409


def test_purging_and_installing_creates_the_menu_again(installed, client, headers, menu):
    first = {i["id"] for i in menu.tree()}
    assert client.delete(f"{T}/installation?purge=true", headers=headers).status_code == 204
    install(client, headers)
    assert menu.names() == NAMES
    assert first.isdisjoint(i["id"] for i in menu.tree())
