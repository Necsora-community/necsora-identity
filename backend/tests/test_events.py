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
