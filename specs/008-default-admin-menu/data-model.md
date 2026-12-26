# Data model: Default admin menu

## MenuItem (table `menu_items`), one new column

| Field | Type | Notes |
|---|---|---|
| `default_key` | string(64), null | set only on default items |

- Unique index: `customer_id, tenant_id, default_key`.
- `predefined` is true when `default_key` is set.

## Default items

| `default_key` | Description | URL | Parent | Position on creation |
|---|---|---|---|---|
| `admin` | admin | none | none | after the existing top-level items |
| `admin.users` | users | `/admin/users` | `admin` | 0 |
| `admin.agents` | agents | `/admin/agents` | `admin` | 1 |
| `admin.groups` | groups | `/admin/groups` | `admin` | 2 |
| `admin.roles` | roles | `/admin/roles` | `admin` | 3 |
| `admin.profiles` | profiles | `/admin/profiles` | `admin` | 4 |
| `admin.menu` | menu | `/admin/menu` | `admin` | 5 |

Each has exactly one role: the administrator role.

## Administrator role

A `Role` with `module = necsora-identity`, `name = administrator` and no permissions, assigned to
the group `admin` of `necsora-identity`.

## Lifecycle

| Event | Effect |
|---|---|
| Install, upgrade, reinstall | missing role, assignment and items are created; defaults restored |
| Uninstall keeping the data | nothing changes |
| Purge | deleted with the rest of the tenant; recreated by the next install |
