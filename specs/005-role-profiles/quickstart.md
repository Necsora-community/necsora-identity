# Quickstart: validate profiles

Prerequisites: 001 and 003 implemented.

```bash
make install && make test && make lint
make dev      # authentication disabled
```

Use [the operations](contracts/api.md).

| # | Do | Expect |
|---|---|---|
| 1 | Profile with two roles, assigned to a user | permissions of both |
| 2 | Assign it to a group instead; add the user | the same, source group with `profileId` |
| 3 | Expire the profile | nothing from it; a role also assigned directly still counts |
| 4 | Set `validFrom` and `validTo` to today | valid |
| 5 | Add a role to the profile | held from the next check |
| 6 | Delete a role of the profile | gone from the profile |
| 7 | Delete the profile | assignments gone, roles remain |
| 8 | Assign to an agent without the scope | not allowed |
