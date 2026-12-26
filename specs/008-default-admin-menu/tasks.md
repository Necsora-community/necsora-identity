---
description: "Task list for the default admin menu"
---

# Tasks: Default admin menu

**Input**: `specs/008-default-admin-menu/`: [plan.md](plan.md), [spec.md](spec.md),
[research.md](research.md), [data-model.md](data-model.md), [contracts/](contracts/),
[quickstart.md](quickstart.md)

**Tests**: included, written before the code they test.

## Format: `[ID] [P?] [Story] Description`

---

## Phase 1: Setup

- [X] T001 Confirm that `make test` and `make lint` are green (tools are in `.venv/`) and that the last migration is `backend/necsora_identity/migrations/versions/0012_menus.py`; stop if not

---

## Phase 2: Foundational (blocks all stories)

- [X] T002 In `backend/necsora_identity/models.py` add to `MenuItem` the column `default_key` (String(64), nullable, "set only on default items"), a unique index on `customer_id, tenant_id, default_key`, and the property `predefined` (true when `default_key` is set)
- [X] T003 Add `backend/necsora_identity/migrations/versions/0013_default_menu.py` (down_revision `0012`, with downgrade; column and unique index, passing `schema=` as `0007_module_groups.py` does) and set the expected head to `0013` in `backend/tests/test_migrations.py`

**Checkpoint**: migrations apply, existing tests pass.

---

## Phase 3: User Story 1 - Find the administration menu ready (P1) 🎯 MVP

**Goal**: installing the module creates the role, its assignment and the seven protected items.

**Independent test**: install in an empty tenant and read the menu of a member of the `admin` group.

### Tests (write first, see them fail)

- [X] T004 [P] [US1] Create `backend/tests/test_default_menu.py`: after `PUT /v1/tenants/fit-point/installation`, `listMenuItems` returns the seven items of `data-model.md` with `predefined: true`, their URLs and one role each; `listRoles?module=necsora-identity` returns `administrator` without permissions, assigned to identity's `admin` group; a member of that group and a user given the role directly see all seven; others see none; on a default item, changing `description`, `url` or `parentId`, `deleteMenuItem`, `addMenuItemRole` and `removeMenuItemRole` are 409, while `notes` and `position` can change; a tenant item under `admin` is accepted, and its holder sees `admin` with `accessible: false`; renaming or deleting the role is 409; a tenant item has `predefined: false`
- [X] T005 [P] [US1] In `backend/tests/test_events.py` check that the first install publishes `role.created`, `role.assigned` and seven `menu-item.created`, each with the administrator role in `roleIds`

### Implementation

- [X] T006 [US1] In `backend/necsora_identity/menus.py` add `check_not_default(item)` (raises `Conflict`), call it from `delete_item` and, when `description`, `url` or `parent_id` would change, from `update`; add `insert_default`, which creates an item with a `default_key` and a role and publishes one `menu-item.created` including the role, without applying `MAX_ITEMS`
- [X] T007 [US1] Create `backend/necsora_identity/default_menu.py` with `set_up(session, bus, tenant)`: take `lock_tenant`; call `permissions.set_up_module(session, bus, tenant, COMPONENT, {}, {"administrator": set()})`; give the role with `permissions.assign` to the group of module `COMPONENT` named `admin`; create through `menus.insert_default` the items of the table in `data-model.md` (`admin` with the default position, children at positions 0 to 5)
- [X] T008 [US1] In `backend/necsora_identity/installation.py` call `default_menu.set_up` in `on_install`, after `modules.set_up_groups`
- [X] T009 [US1] In `backend/necsora_identity/api/menus.py` add `predefined: bool` to `MenuItemOut`, set it in `_out`, and call `menus.check_not_default` in `add_menu_item_role` and `remove_menu_item_role`
- [X] T010 [P] [US1] In `api/openapi.yaml` add the required boolean `predefined` to `MenuItemOut` and describe the refusals of `contracts/api.md` on the four operations, matching the docstrings of `api/menus.py`
- [X] T011 [US1] Update the tests that install and expected nothing else: in `backend/tests/test_menus.py`, `test_admin_membership_alone_adds_nothing` must use the `admin` group of another module (set up with `setUpModuleGroups`); in `backend/tests/test_installation.py`, the role and menu assertions after a reinstall must expect the role `administrator` and the seven default items; run the whole suite and fix any other expectation of the same kind

**Checkpoint**: US1 works; `make test` is green.

---

## Phase 4: User Story 2 - Set up again without duplicates (P2)

**Goal**: installing again restores what is missing and keeps what the tenant added.

**Independent test**: set up twice and check that there is one `admin` item.

- [X] T012 [US2] In `backend/tests/test_default_menu.py` cover, reinstalling with uninstall then install: no duplicates and no new events; tenant items and the `notes` and `position` of defaults are kept; a removed assignment to the `admin` group comes back; a tenant's own top-level `admin` is left as it is; a tenant at 1000 items that lacks the defaults gets them; purge then install creates them again. Simulate a tenant set up before this feature by deleting the default items, their roles and the role from the database
- [X] T013 [US2] In `backend/necsora_identity/default_menu.py` make `set_up` idempotent: find existing items by `default_key`, create only the missing ones, put `description`, `url`, `parent_id` and the role back to the defined values, keep `notes` and `position`, publish `menu-item.updated` only for items that changed

**Checkpoint**: both stories work.

---

## Phase 5: Polish

- [X] T014 [P] Document the default menu in `README.md` (what it does, including that being in identity's `admin` group now shows it, and that other `admin` groups add nothing) and in `component.yaml` (`agent.summary`)
- [X] T015 Release version 0.13.0: `backend/pyproject.toml`, `component.yaml` (version and image), `api/openapi.yaml`, `events/asyncapi.yaml`, `README.md` (status and `^0.13`), `CHANGELOG.md` (say that installing 0.13 is what creates the menu); reinstall the package so that `__version__` follows
- [X] T016 Run `make test`, `make lint` and the scenarios of `specs/008-default-admin-menu/quickstart.md`

---

## Dependencies and order

- Phase 1 → Phase 2 → US1 → US2 → Polish.
- US2 extends the setup written in US1.
- Within US1: T004 and T005 first; T006 → T007 → T008; T009 after T006; T011 after T008.

## Parallel examples

- **US1**: T004 and T005 together; T010 beside T009.
- **US2**: none, the implementation follows its test.

## Implementation strategy

MVP: phases 1 to 3. Do not release without phase 4: an upgrade of a tenant that already has the
menu would fail on the unique index. Commit after each task or logical group.
