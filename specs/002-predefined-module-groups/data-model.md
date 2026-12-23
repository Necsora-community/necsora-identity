# Data model: Predefined module groups

Migration `0007`. No new table.

## Change to Group (001)

- New column `module` string(64), not null, `''` for ordinary groups;
  `^[a-z][a-z0-9]*(-[a-z0-9]+)*$` otherwise.
- The unique constraint becomes `customer_id, tenant_id, module, name_key` (FR-003 of 001, FR-005).
- Predefined means `module != ''`: `valid_to` is empty and name and dates cannot change (FR-003,
  FR-009). Members are managed as for any group (FR-004).

## States

```text
setup of a module ──► predefined group ──withdrawn or module removed──► ordinary group
```

Purging identity in a tenant deletes its groups; modules create theirs again when installed again.
