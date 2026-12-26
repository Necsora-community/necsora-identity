# Quickstart: validate the default admin menu

## Automated

```bash
make test
make lint
```

`backend/tests/test_default_menu.py` covers the acceptance scenarios of [spec.md](spec.md).

## By hand

Start with authentication disabled (`make dev`), then:

```bash
T=http://localhost:8080/v1/tenants/demo
curl -X PUT $T/installation -H 'Content-Type: application/json' -d '{}'
curl $T/menu-items
curl "$T/roles?module=necsora-identity"
curl $T/groups
```

Expected: seven items with `predefined: true` ([data-model.md](data-model.md)), one role
`administrator`, and the groups `admin` and `users`.

1. Add a user to the group `admin`; `GET $T/subjects/{userId}/menu` returns the seven items.
2. A user outside the group gets an empty menu.
3. `DELETE $T/menu-items/{id}` of a default item answers `409`.
4. Repeat the `PUT`: still seven items.
