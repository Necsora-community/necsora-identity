# Quickstart: validate group inheritance

Prerequisites: features 001 and 003 implemented; `make install`.

```bash
make test     # includes backend/tests/test_group_inheritance.py and the contract tests
make lint
make dev      # http://localhost:8080/docs, authentication disabled
```

Create groups A, B, C and a user U with the operations of 001, then use
[the operations](contracts/api.md).

| # | Do | Expect |
|---|---|---|
| 1 | A inherits B; add U to A | U in B with `direct: false`, `viaGroupIds: [A]`; adding to B does not add to A |
| 2 | B inherits C | U also in C, origin A |
| 3 | C inherits A | 409, cycle |
| 4 | Remove U from C | 409, names A |
| 5 | Add U to B, then remove U from A | U stays in B (direct) and C |
| 6 | Build a chain of 10 relations, add an 11th | 409, too long |
| 7 | A inherits B again; expire A | A still lists U; B does not list U through A |
| 8 | Expire B instead | B still lists U; B is not among U's groups; nothing passes on to C |
| 9 | Assign a role to C, check U's permission | granted while the chain is valid |
| 10 | Delete B | its relations are gone, one `deleted` event each |

Performance (PostgreSQL): 10,000 members at the bottom of a 10-level chain; measure the goals in
[plan.md](plan.md#technical-context).
