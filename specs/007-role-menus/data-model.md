# Data model: Menus by role

## MenuItem (table `menu_items`)

| Field | Type | Notes |
|---|---|---|
| `id` | string(26) | primary key |
| `customer_id` | string(64) | from the token |
| `tenant_id` | string(64) | from the path |
| `parent_id` | string(26), null | a `menu_items.id` of the same tenant; null for top level |
| `description` | string(200) | 1 to 200 characters, not blank; need not be unique |
| `notes` | string(2000), null | |
| `url` | string(2000), null | see [research.md](research.md#accepted-urls) |
| `position` | integer | 0 to 1000000 |
| `created_at` | UTC datetime | |

- Index: `customer_id, tenant_id, parent_id`.
- No cycle; a path from a top-level item has at most 10 items.
- An item with children cannot be deleted.
- At most 1000 per tenant.

## MenuItemRole (table `menu_item_roles`)

| Field | Type | Notes |
|---|---|---|
| `menu_item_id` | string(26) | |
| `role_id` | string(26) | a role of the same tenant |
| `customer_id`, `tenant_id` | string(64) | |

- Primary key: `menu_item_id, role_id`. Index: `role_id`.
- Deleted with the item, with the role, and on purge.

## Subject menu (computed, not stored)

An item is **visible** if one of its roles is held today by an active user or agent. The menu holds
the visible items and all their ancestors. An ancestor that is not visible itself has
`accessible: false` and no URL.

Depth first; siblings ordered by `position`, then `id`.
