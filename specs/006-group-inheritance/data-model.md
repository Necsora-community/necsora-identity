# Data model: Group inheritance

## GroupInheritance (table `group_inheritances`)

"`group_id` inherits from `inherited_group_id`": members of the first are members of the second.

| Field | Type | Notes |
|---|---|---|
| `customer_id` | string(64) | from the token |
| `tenant_id` | string(64) | from the path |
| `group_id` | string(26) | the inheriting group |
| `inherited_group_id` | string(26) | the inherited group |
| `created_at` | UTC datetime | |

- Primary key: `customer_id, tenant_id, group_id, inherited_group_id`.
- Index: `customer_id, tenant_id, inherited_group_id`.
- Both groups exist in the same customer and tenant (FR-001).
- No self relation, no cycle, at most 10 relations in a chain (FR-004, FR-013).
- No validity dates. Created or deleted, never changed.
- Deleted with either group, and on purge (before the groups).

## Effective membership (computed, not stored)

| Field | Meaning |
|---|---|
| `direct` | the member was added to this group |
| `viaGroupIds` | other groups with a direct addition from which the membership reaches this one |

A member appears once per group (FR-011). `direct` is false only when inherited alone.

## Assumed from 001

- `groups`: `id`, `customer_id`, `tenant_id`, `valid_from` (date), `valid_to` (date, optional),
  both ends included, UTC days.
- Direct memberships: `group_id`, `member_type` (`user` or `agent`), `member_id`; one row per pair;
  removed when a user is deactivated or an agent revoked.
