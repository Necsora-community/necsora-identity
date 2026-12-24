# Quickstart: validate menus by role

```bash
make install
make test     # includes backend/tests/test_menus.py and the contract tests
make lint
make dev      # http://localhost:8080/docs, authentication disabled
```

Create a user U and roles R1 and R2 with the existing operations, then use
[the operations](contracts/api.md).

| # | Do | Expect |
|---|---|---|
| 1 | Create `Sales`, then `Invoices` under it | tree of two levels |
| 2 | Give R1 to U and to `Invoices` | U's menu: `Sales` (`accessible: false`, no URL), `Invoices` |
| 3 | Add R2 to `Sales`, give R2 to U | `Sales` is accessible, with URL |
| 4 | Take R1 from U | U's menu: `Sales` only |
| 5 | Move `Sales` under `Invoices` | 409 |
| 6 | Delete `Sales` | 409, it has children |
| 7 | Build 10 levels, add an 11th | 409 |
| 8 | Create an item with URL `javascript:alert(1)` | 422 |
| 9 | Delete R2 | it leaves `Sales`; one `menu-item.updated` |
| 10 | Deactivate U | empty menu |

Performance (PostgreSQL): 500 items; measure the goal in [plan.md](plan.md#technical-context).

## Measured (2026-12-24)

PostgreSQL 17 in a local container, one client, 200 requests. Menu of a person with 500 visible
items: median 19 ms, p95 74 ms (goal: under 1 second).

Scenarios 1 to 10 passed on the same server. In 20 rounds of two concurrent moves of two items
under each other, one got 200 and the other 409 every time.
