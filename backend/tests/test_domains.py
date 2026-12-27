"""Fields with a finite set of values reference the domain tables."""

from datetime import date

import pytest
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from necsora_identity.models import Base, EnumUserStatus, User

USERS = "/v1/tenants/t/users"


def create_user(client, auth):
    body = {"email": "ada@example.test", "displayName": "Ada"}
    response = client.post(USERS, json=body, headers=auth(auth.ADMIN))
    assert response.status_code == 201, response.text
    return response.json()


def test_every_value_has_its_descriptions(client):
    domains = [t for name, t in Base.metadata.tables.items() if name.startswith("enum_")]
    assert domains
    with client.app.state.engine.connect() as connection:
        for table in domains:
            rows = connection.execute(select(table)).all()
            assert rows, table.name
            for row in rows:
                assert row.description and row.description_it and row.description_en
                assert row.valid_from <= date.today() and row.valid_to is None


def test_rows_reference_the_value_and_the_api_keeps_the_code(client, auth):
    assert create_user(client, auth)["status"] == "active"
    query = text("SELECT code FROM users JOIN enum_user_status USING (id_enum_user_status)")
    with client.app.state.engine.connect() as connection:
        assert connection.execute(query).scalar() == "active"


@pytest.mark.parametrize("code", ["unknown", "deactivated"])
def test_an_unknown_or_expired_value_is_refused(client, auth, code):
    created = create_user(client, auth)
    with Session(client.app.state.engine) as session, session.begin():
        expired = select(EnumUserStatus).where(EnumUserStatus.code == "deactivated")
        session.scalar(expired).valid_to = date(2026, 1, 31)
    with (
        pytest.raises(ValueError, match="enum_user_status"),
        Session(client.app.state.engine) as session,
    ):
        user = session.scalar(select(User).where(User.id == created["id"]))
        user.status = code
        session.commit()


def test_an_expired_value_can_still_be_read(client, auth):
    create_user(client, auth)
    with Session(client.app.state.engine) as session, session.begin():
        session.scalar(
            select(EnumUserStatus).where(EnumUserStatus.code == "active")
        ).valid_to = date(2026, 1, 31)
    with Session(client.app.state.engine) as session:
        user = session.scalar(select(User).where(User.status == "active"))
        assert user.status == "active"
