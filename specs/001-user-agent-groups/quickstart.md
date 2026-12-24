# Quickstart: validate groups

```bash
make install
make test     # includes backend/tests/test_groups.py and the contract tests
make lint
make dev      # http://localhost:8080/docs, authentication disabled
```

Create a user and an agent, then use [the operations](contracts/api.md).

| # | Do | Expect |
|---|---|---|
| 1 | Create `Sales`, then `sales` | 201, then 409 |
| 2 | Add the user and the agent; add the user again | two members, told apart by `memberType`; no error |
| 3 | Put the user in a second group, list their groups | both |
| 4 | Set `validTo` before `validFrom` | 422 |
| 5 | Expire a group | members still listed; group not among the member's groups |
| 6 | Deactivate the user | user and their agent leave all groups |
| 7 | Delete a group | gone; user and agent unchanged |
| 8 | Read the group with another tenant in the path | 404 |

Performance (PostgreSQL): a group of 10,000 members; measure the goals in
[plan.md](plan.md#technical-context).

## Measured (2026-12-23)

PostgreSQL 17 in a local container, one client, 200 requests each, 10,000 users in one group, p95:

| Request | p95 |
|---|---|
| first page of members (200 items) | 7.9 ms |
| a middle page of members (200 items) | 7.5 ms |
| groups of a member | 6.0 ms |

Scenarios 1 to 8 passed on the same server, as did concurrent creation, addition, deactivation and
deletion.
