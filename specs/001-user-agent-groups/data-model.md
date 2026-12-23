# Data model: Groups of users and agents

Migration `0006`. Every row is keyed by customer and tenant (FR-010, FR-011).

## Group (table `groups`)

| Field | Type | Rules |
|---|---|---|
| `id` | string(26) | ULID, primary key, never reused (FR-012) |
| `customer_id`, `tenant_id` | string(64) | |
| `name` | string(100) | required |
| `name_key` | string(300) | case-folded name; unique with customer and tenant |
| `valid_from` | date | defaults to the day of creation (FR-013) |
| `valid_to` | date, optional | not before `valid_from` (FR-014) |
| `created_at` | UTC datetime | |

Valid on day D: `valid_from <= D` and (`valid_to` is empty or `D <= valid_to`).

## GroupMember (table `group_members`)

| Field | Type | Rules |
|---|---|---|
| `group_id` | string(26) | references `groups.id` |
| `member_id` | string(26) | id of a user or of an agent client |
| `member_type` | string(5) | `user` or `agent` |
| `customer_id`, `tenant_id` | string(64) | same as the group |
| `added_at` | UTC datetime | |

- Primary key `group_id, member_id`; index `customer_id, tenant_id, member_id, group_id`.
- Only active users and agents of the same tenant can be added.
- Removed with the group, on deactivation or revocation (FR-007), and on purge.
- Purge order: memberships, groups, agents, users.

## Reads

- Members of a group: all of them, valid group or not (FR-016).
- Groups of a member: only groups valid today (FR-016).
