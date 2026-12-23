# Quickstart: validate roles and permissions

Prerequisites: 001 and 002 implemented.

```bash
make install && make test && make lint
make dev      # authentication disabled
```

Use [the operations](contracts/api.md).

| # | Do | Expect |
|---|---|---|
| 1 | Set up `billing` with function `issue-invoice` (scope `billing:write`) and role `accountant` | permission declared, role predefined |
| 2 | Check a user with no role | `allowed: false` |
| 3 | Assign `accountant` to the user | `true`, source direct |
| 4 | Assign it to a group instead; add the user | `true`, source group |
| 5 | Expire the group | `false` |
| 6 | Assign to an agent with scope `billing:read` only | `false`; with `billing:write`, `true` |
| 7 | Edit or delete `accountant` | 409 |
| 8 | Remove the module's permissions | check `false`; role ordinary, `accountant (billing)` |
| 9 | Deactivate the user | `false`, assignments gone |
| 10 | Migrate a database with users holding old roles | users kept, no role, no assignment |
