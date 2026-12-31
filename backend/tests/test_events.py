"""Events published through the outbox when the directory changes."""

import json
import time
from pathlib import Path

import jsonschema
from sqlalchemy import select

EVENTS_DIR = Path(__file__).parent.parent.parent / "events"


def wait_until(condition, timeout=5.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if condition():
            return True
        time.sleep(0.05)
    return condition()


def published_events(client):
    return [json.loads(payload) for _, payload in client.app.state.bus.broker.published]


def outbox(client):
    tables = client.app.state.bus.tables
    with client.app.state.engine.connect() as connection:
        return connection.execute(select(tables.outbox)).mappings().all()


def scenario(client, headers):
    base = "/v1/tenants/fit-point"
    ada = client.post(
        f"{base}/users",
        json={"email": "a@example.test", "displayName": "Ada", "role": "admin"},
        headers=headers,
    ).json()
    agent = client.post(
        f"{base}/agent-clients",
        json={"ownerUserId": ada["id"], "name": "bot", "scopes": ["necsora-catalog:read"]},
        headers=headers,
    ).json()
    client.post(f"{base}/users/{ada['id']}/deactivation", headers=headers)
    return ada, agent


def test_changes_publish_events(client, auth):
    headers = {**auth(auth.READ, auth.ADMIN, customer="marco"), "X-Correlation-Id": "corr-42"}
    ada, agent = scenario(client, headers)

    assert wait_until(lambda: len(published_events(client)) == 4)
    events = published_events(client)
    component = client.app.state.component
    assert [e["type"].removeprefix(f"com.necsora.{component}.") for e in events] == [
        "user.created",
        "agent-client.registered",
        "agent-client.revoked",  # the agent of the deactivated person
        "user.deactivated",
    ]
    assert all(e["source"] == f"/{component}" for e in events)
    assert all(e["correlationid"] == "corr-42" for e in events)
    assert all(e["customerid"] == "marco" and e["tenantid"] == "fit-point" for e in events)
    assert events[0]["subject"] == ada["id"]
    assert events[1]["data"]["ownerUserId"] == ada["id"]
    assert events[2]["data"] == {"agentClientId": agent["id"], "reason": "owner-deactivated"}
    # The broker sees an event just before its outbox row is marked as published.
    assert wait_until(lambda: all(row["published_at"] is not None for row in outbox(client)))


def test_event_data_matches_declared_schemas(client, auth):
    scenario(client, auth(auth.READ, auth.ADMIN))
    assert wait_until(lambda: len(published_events(client)) == 4)
    for event in published_events(client):
        name = event["type"].split(".", 3)[3]  # agent-client.registered
        schema = json.loads((EVENTS_DIR / f"{name}.json").read_text(encoding="utf-8"))
        jsonschema.validate(event["data"], schema)


def test_failed_request_publishes_nothing(client, auth):
    headers = auth(auth.ADMIN)
    base = "/v1/tenants/fit-point"
    client.post(f"{base}/users", json={"email": "nope", "displayName": "x"}, headers=headers)  # 422
    client.post(f"{base}/users/01ARZ3NDEKTSV4RRFFQ69G5FAV/deactivation", headers=headers)  # 404
    assert outbox(client) == []


def test_repeated_changes_publish_once(client, auth):
    headers = auth(auth.READ, auth.ADMIN)
    ada, _ = scenario(client, headers)
    client.post(f"/v1/tenants/fit-point/users/{ada['id']}/deactivation", headers=headers)  # again
    assert wait_until(lambda: len(published_events(client)) == 4)
    time.sleep(0.2)
    assert len(published_events(client)) == 4


def group_events(client):
    component = client.app.state.component
    prefix = f"com.necsora.{component}.group."
    return [e for e in published_events(client) if e["type"].startswith(prefix)]


def test_group_changes_publish_events(client, auth):
    headers = auth(auth.READ, auth.ADMIN)
    base = "/v1/tenants/fit-point"
    user = client.post(
        f"{base}/users", json={"email": "a@example.test", "displayName": "Ada"}, headers=headers
    ).json()["id"]
    agent, other = (
        client.post(
            f"{base}/agent-clients",
            json={"ownerUserId": user, "name": name, "scopes": ["necsora-catalog:read"]},
            headers=headers,
        ).json()["id"]
        for name in ("bot", "other")
    )
    group = client.post(f"{base}/groups", json={"name": "Sales"}, headers=headers).json()
    members = f"{base}/groups/{group['id']}/members"
    for member in (user, agent, other):
        client.put(f"{members}/{member}", headers=headers)
    client.put(f"{members}/{user}", headers=headers)  # again: no event
    client.delete(f"{members}/{user}", headers=headers)
    client.delete(f"{members}/{user}", headers=headers)  # again: no event
    client.put(f"{members}/{user}", headers=headers)
    client.post(f"{base}/agent-clients/{agent}/revocation", headers=headers)
    client.post(f"{base}/users/{user}/deactivation", headers=headers)  # and the other agent

    assert wait_until(lambda: len(group_events(client)) == 9)
    time.sleep(0.2)
    events = group_events(client)
    names = [e["type"].split(".", 3)[3] for e in events]
    assert (
        names
        == ["group.created"]
        + ["group.member-added"] * 3
        + [
            "group.member-removed",
            "group.member-added",
        ]
        + ["group.member-removed"] * 3
    )
    assert all(e["subject"] == group["id"] for e in events)
    assert events[0]["data"] == {
        "groupId": group["id"],
        "name": "Sales",
        "module": None,
        "validFrom": group["validFrom"],
        "validTo": None,
    }
    assert events[1]["data"] == {"groupId": group["id"], "memberId": user, "memberType": "user"}
    for name, event in zip(names, events, strict=True):
        schema = json.loads((EVENTS_DIR / f"{name}.json").read_text(encoding="utf-8"))
        jsonschema.validate(event["data"], schema)


def test_updating_and_deleting_a_group_publish_events(client, auth):
    headers = auth(auth.READ, auth.ADMIN)
    base = "/v1/tenants/fit-point"
    user = client.post(
        f"{base}/users", json={"email": "a@example.test", "displayName": "Ada"}, headers=headers
    ).json()["id"]
    group = client.post(f"{base}/groups", json={"name": "Sales"}, headers=headers).json()
    path = f"{base}/groups/{group['id']}"
    client.put(f"{path}/members/{user}", headers=headers)
    client.patch(path, json={"name": "Sales"}, headers=headers)  # nothing changes: no event
    client.patch(path, json={}, headers=headers)
    client.patch(path, json={"name": "Marketing"}, headers=headers)
    client.delete(path, headers=headers)

    assert wait_until(lambda: len(group_events(client)) == 4)
    time.sleep(0.2)
    events = group_events(client)
    names = [e["type"].split(".", 3)[3] for e in events]
    # deleting says it all: no member-removed for the members of a deleted group
    assert names == ["group.created", "group.member-added", "group.updated", "group.deleted"]
    assert events[2]["data"]["name"] == "Marketing"
    assert events[3]["data"] == {"groupId": group["id"]}
    for name, event in zip(names, events, strict=True):
        schema = json.loads((EVENTS_DIR / f"{name}.json").read_text(encoding="utf-8"))
        jsonschema.validate(event["data"], schema)


def test_predefined_groups_publish_events(client, auth):
    headers = auth(auth.READ, auth.ADMIN, auth.SETUP)
    path = "/v1/tenants/fit-point/modules/billing/groups"
    client.put(path, json={"groups": ["Editors"]}, headers=headers)
    client.put(path, json={"groups": ["Editors"]}, headers=headers)  # nothing new: no event
    client.delete(path, headers=headers)

    # admin, users and Editors are created, then withdrawn
    assert wait_until(lambda: len(group_events(client)) == 6)
    time.sleep(0.2)
    events = [e for e in group_events(client) if e["data"]["name"].startswith("Editors")]
    created, updated = events
    assert created["type"].endswith("group.created") and created["data"]["module"] == "billing"
    assert updated["type"].endswith("group.updated") and updated["data"]["module"] is None
    assert updated["data"]["name"] == "Editors (billing)"
    for name, event in (("group.created", created), ("group.updated", updated)):
        schema = json.loads((EVENTS_DIR / f"{name}.json").read_text(encoding="utf-8"))
        jsonschema.validate(event["data"], schema)


def test_role_changes_publish_events(client, auth):
    headers = auth(auth.READ, auth.ADMIN)
    base = "/v1/tenants/fit-point"
    user = client.post(
        f"{base}/users", json={"email": "a@example.test", "displayName": "Ada"}, headers=headers
    ).json()["id"]
    role = client.post(f"{base}/roles", json={"name": "Clerk"}, headers=headers).json()["id"]
    path = f"{base}/roles/{role}"
    client.patch(path, json={"name": "Clerk"}, headers=headers)  # nothing changes
    client.patch(path, json={"name": "Auditor"}, headers=headers)
    client.put(f"{path}/assignments/{user}", headers=headers)
    client.put(f"{path}/assignments/{user}", headers=headers)
    client.delete(f"{path}/assignments/{user}", headers=headers)
    client.delete(f"{path}/assignments/{user}", headers=headers)
    group = client.post(f"{base}/groups", json={"name": "Sales"}, headers=headers).json()["id"]
    client.put(f"{path}/assignments/{group}", headers=headers)
    client.delete(f"{base}/groups/{group}", headers=headers)
    client.put(f"{path}/assignments/{user}", headers=headers)
    client.post(f"{base}/users/{user}/deactivation", headers=headers)
    client.delete(path, headers=headers)

    def events():
        return [e for e in published_events(client) if ".role." in e["type"]]

    assert wait_until(lambda: len(events()) == 9)
    time.sleep(0.2)
    names = [e["type"].split(".", 3)[3] for e in events()]
    assert names == [
        "role.created",
        "role.updated",
        "role.assigned",
        "role.unassigned",
        "role.assigned",
        "role.unassigned",
        "role.assigned",
        "role.unassigned",
        "role.deleted",
    ]
    for name, event in zip(names, events(), strict=True):
        assert event["subject"] == role
        schema = json.loads((EVENTS_DIR / f"{name}.json").read_text(encoding="utf-8"))
        jsonschema.validate(event["data"], schema)


def test_profile_changes_publish_events(client, auth):
    headers = auth(auth.READ, auth.ADMIN)
    base = "/v1/tenants/fit-point"
    user = client.post(
        f"{base}/users", json={"email": "a@example.test", "displayName": "Ada"}, headers=headers
    ).json()["id"]
    role = client.post(f"{base}/roles", json={"name": "Clerk"}, headers=headers).json()["id"]
    profile = client.post(f"{base}/profiles", json={"name": "Office"}, headers=headers).json()
    path = f"{base}/profiles/{profile['id']}"
    client.put(f"{path}/roles/{role}", headers=headers)
    client.put(f"{path}/roles/{role}", headers=headers)  # nothing new
    client.patch(path, json={"name": "Office"}, headers=headers)
    client.put(f"{path}/assignments/{user}", headers=headers)
    client.put(f"{path}/assignments/{user}", headers=headers)
    client.delete(f"{base}/roles/{role}", headers=headers)
    client.post(f"{base}/users/{user}/deactivation", headers=headers)
    client.delete(path, headers=headers)

    def events():
        return [e for e in published_events(client) if ".profile." in e["type"]]

    assert wait_until(lambda: len(events()) == 6)
    time.sleep(0.2)
    names = [e["type"].split(".", 3)[3] for e in events()]
    assert names == [
        "profile.created",
        "profile.updated",
        "profile.assigned",
        "profile.updated",
        "profile.unassigned",
        "profile.deleted",
    ]
    assert events()[1]["data"]["roleIds"] == [role]
    assert events()[3]["data"]["roleIds"] == []
    for name, event in zip(names, events(), strict=True):
        assert event["subject"] == profile["id"]
        schema = json.loads((EVENTS_DIR / f"{name}.json").read_text(encoding="utf-8"))
        jsonschema.validate(event["data"], schema)


def test_inheritance_publishes_one_event_per_relation(client, auth):
    headers = auth(auth.READ, auth.ADMIN)
    base = "/v1/tenants/fit-point"
    user = client.post(
        f"{base}/users", json={"email": "a@example.test", "displayName": "Ada"}, headers=headers
    ).json()["id"]
    a, b, c = (
        client.post(f"{base}/groups", json={"name": n}, headers=headers).json()["id"] for n in "abc"
    )
    client.put(f"{base}/groups/{a}/members/{user}", headers=headers)
    client.put(f"{base}/groups/{a}/inherited-groups/{b}", headers=headers)
    client.put(f"{base}/groups/{a}/inherited-groups/{b}", headers=headers)
    client.put(f"{base}/groups/{b}/inherited-groups/{c}", headers=headers)
    client.delete(f"{base}/groups/{b}/inherited-groups/{c}", headers=headers)
    client.delete(f"{base}/groups/{b}/inherited-groups/{c}", headers=headers)
    client.delete(f"{base}/groups/{b}", headers=headers)
    client.delete(f"{base}/installation?purge=true", headers=headers)

    def events():
        return [e for e in published_events(client) if ".group-inheritance." in e["type"]]

    assert wait_until(lambda: len(events()) == 4)
    time.sleep(0.2)
    names = [e["type"].split(".", 3)[3].split(".")[1] for e in events()]
    assert names == ["created", "created", "deleted", "deleted"]
    assert [e["subject"] for e in events()] == [a, b, b, a]
    assert events()[0]["data"] == {"groupId": a, "inheritedGroupId": b}
    assert len([e for e in group_events(client) if e["type"].endswith("member-added")]) == 1
    for name, event in zip(names, events(), strict=True):
        schema = EVENTS_DIR / f"group-inheritance.{name}.json"
        jsonschema.validate(event["data"], json.loads(schema.read_text(encoding="utf-8")))


def test_menu_items_publish_events(client, auth):
    headers = auth(auth.READ, auth.ADMIN)
    base = "/v1/tenants/fit-point"
    role, other = (
        client.post(f"{base}/roles", json={"name": n}, headers=headers).json()["id"] for n in "ro"
    )
    body = {"description": "Sales", "notes": "private"}
    item = client.post(f"{base}/menu-items", json=body, headers=headers).json()["id"]
    path = f"{base}/menu-items/{item}"
    client.patch(path, json={"url": "/sales"}, headers=headers)
    client.patch(path, json={"url": "/sales"}, headers=headers)  # nothing changes
    client.put(f"{path}/roles/{role}", headers=headers)
    client.put(f"{path}/roles/{role}", headers=headers)
    client.delete(f"{path}/roles/{role}", headers=headers)
    client.delete(f"{path}/roles/{role}", headers=headers)
    client.put(f"{path}/roles/{other}", headers=headers)
    client.delete(f"{base}/roles/{other}", headers=headers)
    client.delete(path, headers=headers)

    def events():
        return [e for e in published_events(client) if ".menu-item." in e["type"]]

    assert wait_until(lambda: len(events()) == 7)
    time.sleep(0.2)
    names = [e["type"].split(".", 3)[3].split(".")[1] for e in events()]
    assert names == ["created"] + ["updated"] * 5 + ["deleted"]
    assert [e["data"].get("roleIds") for e in events()] == [
        [], [], [role], [], [other], [], None,
    ]  # fmt: skip
    for name, event in zip(names, events(), strict=True):
        assert event["subject"] == item
        assert "notes" not in event["data"]
        schema = EVENTS_DIR / f"menu-item.{name}.json"
        jsonschema.validate(event["data"], json.loads(schema.read_text(encoding="utf-8")))


def test_installing_publishes_the_default_menu_once(client, auth):
    headers = auth(auth.READ, auth.ADMIN)
    base = "/v1/tenants/fit-point"

    def events():
        return [
            e
            for e in published_events(client)
            if e["type"].split(".", 3)[3].startswith(("role.", "menu-item."))
        ]

    client.put(f"{base}/installation", json={}, headers=headers)
    assert wait_until(lambda: len(events()) == 9)
    names = [e["type"].split(".", 3)[3] for e in events()]
    assert names == ["role.created", "role.assigned"] + ["menu-item.created"] * 7
    role = events()[0]["data"]["roleId"]
    for name, event in zip(names, events(), strict=True):
        schema = json.loads((EVENTS_DIR / f"{name}.json").read_text(encoding="utf-8"))
        jsonschema.validate(event["data"], schema)
        if name == "menu-item.created":
            assert event["data"]["roleIds"] == [role]

    client.delete(f"{base}/installation", headers=headers)
    client.put(f"{base}/installation", json={}, headers=headers)
    time.sleep(0.3)
    assert len(events()) == 9


def test_reactivation_publishes_an_event_once(client, auth):
    headers = auth(auth.READ, auth.ADMIN, customer="marco")
    base = "/v1/tenants/fit-point"
    ada = client.post(
        f"{base}/users", json={"email": "a@example.test", "displayName": "Ada"}, headers=headers
    ).json()
    client.post(f"{base}/users/{ada['id']}/deactivation", headers=headers)
    client.post(f"{base}/users/{ada['id']}/reactivation", headers=headers)
    client.post(f"{base}/users/{ada['id']}/reactivation", headers=headers)  # again

    assert wait_until(lambda: len(published_events(client)) == 3)
    last = published_events(client)[-1]
    assert last["type"].endswith(".user.reactivated")
    assert last["data"] == {"userId": ada["id"], "email": "a@example.test"}
