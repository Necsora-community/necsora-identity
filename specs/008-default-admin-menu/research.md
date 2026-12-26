# Research: Default admin menu

## Where the default menu is created

- **Decision**: in `on_install` of identity, after its `admin` and `users` groups.
- **Rationale**: it runs on first install, upgrade and reinstall, in one transaction (FR-006).
  A tenant that already installed 0.12 gets the menu when the application installs 0.13; calling
  install again for the same version does nothing.
- **Alternatives considered**: a data migration (tenants are not listed anywhere unless they hold
  data, and the spec excludes tenants that never set up the module); creating on first read.

## Recognising a default item

- **Decision**: a nullable column `default_key` on `menu_items` (`admin`, `admin.users`, ...),
  unique per customer and tenant.
- **Rationale**: descriptions are not unique, so a tenant's own `admin` item must not be taken for
  the default one. The constraint guarantees SC-002; nulls do not collide.
- **Alternatives considered**: fixed ids (ids are global, items are per tenant); matching by URL.

## The administrator role

- **Decision**: a predefined role of module `necsora-identity` named `administrator`, with no
  permissions, created with `permissions.set_up_module`.
- **Rationale**: predefined roles already cannot be renamed or deleted, and their names do not
  clash with the tenant's own. It only makes items visible; permissions of identity's
  administrators stay as they are.

## Assignment to the `admin` group

- **Decision**: every setup makes sure the group has the role.
- **Rationale**: SC-001. An administrator who removed the assignment gets it back at the next
  upgrade or reinstall.
- **Alternatives considered**: assign only when the role is created (a removal would be kept).

## What is protected on a default item

- **Decision**: refused with 409: changing `description`, `url` or `parentId`, deleting, adding a
  role, removing a role. Allowed: `notes` and `position`.
- **Rationale**: FR-004. Adding a role must be refused too, or someone without the administrator
  role would see the item, against SC-003. `position` only orders siblings, so that the tenant's
  items can be placed around the default ones.
- **Alternatives considered**: refusing `position` as a kind of move.

## Restoring

- **Decision**: a setup creates missing items and roles of items, and puts description, URL and
  parent of existing defaults back to the values in the code. Notes and position are kept.
- **Rationale**: FR-006, and an upgrade may change a conventional URL.

## Limit of 1000 items

- **Decision**: the setup is not refused by the limit; default items count toward it for later
  creations.
- **Rationale**: a full tenant must still be able to upgrade. The tree stays bounded at 1007.

## Conventional URLs

- **Decision**: `admin` has none. Its children: `/admin/users`, `/admin/agents`, `/admin/groups`,
  `/admin/roles`, `/admin/profiles`, `/admin/menu`.
- **Rationale**: paths accepted by 007; `admin` only groups. Without a URL, showing `admin` as the
  way to a tenant item discloses nothing.
