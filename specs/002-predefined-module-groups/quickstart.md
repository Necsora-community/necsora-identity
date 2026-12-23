# Quickstart: validate predefined groups

Prerequisite: 001 implemented.

```bash
make install && make test && make lint
make dev      # authentication disabled
```

Use [the operations](contracts/api.md).

| # | Do | Expect |
|---|---|---|
| 1 | Set up `gym` with `trainers` in tenant T | `trainers` in T, `predefined: true`; none in another tenant |
| 2 | Set up `shop` with `trainers` | two distinct groups |
| 3 | Create an ordinary group `trainers` | 201 |
| 4 | Rename, change dates, delete the predefined group | 409 |
| 5 | Add a member, set up `gym` again with the same list | nothing changes, member kept |
| 6 | Set up `gym` with `[]` | group is ordinary, `trainers (gym)`, keeps its member, can be deleted |
| 7 | Set up with only `necsora-identity:admin` | 403 |
