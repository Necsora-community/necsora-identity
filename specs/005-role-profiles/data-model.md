# Data model: Profiles

Migration `0010`. Every table is keyed by customer and tenant.

| Table | Fields | Key |
|---|---|---|
| `profiles` | `id` ULID, `name` string(100), `name_key` string(300), `valid_from` date, `valid_to` date optional, `created_at` | `id`; unique `name_key` |
| `profile_roles` | `profile_id`, `role_id` | both |
| `profile_assignments` | `profile_id`, `subject_id` string(26), `subject_type` `user`, `agent` or `group`, `assigned_at` | `profile_id, subject_id`; index on `subject_id` |

- `valid_from` defaults to the day of creation (FR-010); `valid_to` not before it (FR-011).
- Outside its validity a profile grants nothing but keeps roles and assignments (FR-013).
- Deleting a profile drops its roles and assignments; deleting a role drops it from profiles.
- Purge deletes all three, before roles.
