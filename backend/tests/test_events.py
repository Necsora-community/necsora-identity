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
    org = client.post(
        "/v1/organizations", json={"slug": "acme", "name": "Acme"}, headers=headers
    ).json()
    ada = client.post(
        "/v1/users", json={"email": "a@example.test", "displayName": "Ada"}, headers=headers
    ).json()
    client.put(
        f"/v1/organizations/{org['id']}/members/{ada['id']}",
        json={"role": "member"},
        headers=headers,
    )
    agent = client.post(
        "/v1/agent-clients",
        json={
            "organizationId": org["id"],
            "ownerUserId": ada["id"],
            "name": "bot",
            "scopes": ["necsora-catalog:read"],
        },
        headers=headers,
    ).json()
    client.post(f"/v1/users/{ada['id']}/deactivation", headers=headers)
    return org, ada, agent


def test_changes_publish_events(client, auth):
    headers = {**auth(auth.READ, auth.ADMIN), "X-Correlation-Id": "corr-42"}
    org, ada, agent = scenario(client, headers)

    assert wait_until(lambda: len(published_events(client)) == 5)
    events = published_events(client)
    component = client.app.state.component
    assert [e["type"].removeprefix(f"com.necsora.{component}.") for e in events] == [
        "organization.created",
        "user.created",
        "agent-client.registered",
        "agent-client.revoked",  # the agent of the deactivated person
        "user.deactivated",
    ]
    assert all(e["source"] == f"/{component}" for e in events)
    assert all(e["correlationid"] == "corr-42" for e in events)
    assert events[0]["subject"] == org["id"]
    assert events[2]["data"]["ownerUserId"] == ada["id"]
    assert events[3]["data"] == {
        "agentClientId": agent["id"],
        "organizationId": org["id"],
        "reason": "owner-deactivated",
    }
    assert all(row["published_at"] is not None for row in outbox(client))


def test_event_data_matches_declared_schemas(client, auth):
    scenario(client, auth(auth.READ, auth.ADMIN))
    assert wait_until(lambda: len(published_events(client)) == 5)
    for event in published_events(client):
        name = event["type"].split(".", 3)[3]  # agent-client.registered
        schema = json.loads((EVENTS_DIR / f"{name}.json").read_text(encoding="utf-8"))
        jsonschema.validate(event["data"], schema)


def test_failed_request_publishes_nothing(client, auth):
    headers = auth(auth.ADMIN)
    client.post("/v1/organizations", json={"slug": "Bad Slug", "name": "x"}, headers=headers)  # 422
    client.post("/v1/users/01ARZ3NDEKTSV4RRFFQ69G5FAV/deactivation", headers=headers)  # 404
    assert outbox(client) == []


def test_repeated_changes_publish_once(client, auth):
    headers = auth(auth.READ, auth.ADMIN)
    _, ada, _ = scenario(client, headers)
    client.post(f"/v1/users/{ada['id']}/deactivation", headers=headers)  # already deactivated
    assert wait_until(lambda: len(published_events(client)) == 5)
    time.sleep(0.2)
    assert len(published_events(client)) == 5
