# Data model: Roles and permissions

Migration `0008`. Every table is keyed by customer and tenant.

| Table | Fields | Key |
|---|---|---|
| `permissions` | `module` string(64), `kind` `function` or `data`, `name` string(100), `scope` string(100) | `module, kind, name` |
| `roles` | `id` ULID, `module` string(64) (`''` for the tenant's own), `name` string(100), `name_key` string(300), `created_at` | `id`; unique `module, name_key` |
| `role_permissions` | `role_id`, `module`, `kind`, `name` | all four |
| `role_assignments` | `role_id`, `subject_id` string(26), `subject_type` `user`, `agent` or `group`, `assigned_at` | `role_id, subject_id`; index on `subject_id` |

- `name` of a permission: `^[a-z][a-z0-9-]*$`. `scope`: as the scopes of agent clients.
- Role name: 1 to 100 characters, unique ignoring case (FR-001).
- A tenant's role may only name declared permissions, of any module.
- Purge deletes all four.

**Change to `users`** (migration `0009`): column `role` is dropped (FR-012, FR-013).
