---
description: "Task list for menus by role"
---

# Tasks: Menus by role

**Input**: `specs/007-role-menus/`: [plan.md](plan.md), [spec.md](spec.md),
[research.md](research.md), [data-model.md](data-model.md), [contracts/](contracts/),
[quickstart.md](quickstart.md)

**Tests**: included, written before the code they test.

## Format: `[ID] [P?] [Story] Description`

---

## Phase 1: Setup

- [X] T001 Confirm that `make test` and `make lint` are green (tools are in `.venv/`) and that the last migration is `backend/necsora_identity/migrations/versions/0011_group_inheritances.py`; stop if not

---

## Phase 2: Foundational (blocks all stories)

- [X] T002 Add to `backend/necsora_identity/models.py`, and to the module tables: `MenuItem` (`menu_items`: `id` String(26) key, `customer_id` String(64), `tenant_id` String(64), `parent_id` String(26) "null for top level", foreign key `menu_items.id`, `description` String(200), `notes` String(2000) nullable, `url` String(2000) nullable, `position` Integer, `created_at`; index `customer_id, tenant_id, parent_id`) and `MenuItemRole` (`menu_item_roles`: `menu_item_id`, `role_id`, foreign keys, "Primary key: `menu_item_id, role_id`. Index: `role_id`", `customer_id`, `tenant_id`)
- [X] T003 Add `backend/necsora_identity/migrations/versions/0012_menus.py` (down_revision `0011`, with downgrade, naming the schema as the other migrations do) and expect both tables and version `0012` in `backend/tests/test_migrations.py`
- [X] T004 Create `backend/necsora_identity/menus.py` (rules without HTTP, nothing committed) and `backend/necsora_identity/api/menus.py` (router under `/tenants/{tenantId}`, using `ReadAccess` and `ManageAccess` of `api/access.py`), and include the router in `backend/necsora_identity/main.py` behind `installation.require`
- [X] T005 In `backend/necsora_identity/installation.py` purge `MenuItemRole`, then `MenuItem`, before `Role`

**Checkpoint**: migrations apply, existing tests pass.

---

## Phase 3: User Story 1 - Build the menu tree (P1) 🎯 MVP

**Goal**: administrators create, read, change, move and delete menu items.

**Independent test**: create a top-level item and a child, read the tree back.

### Tests (write first, see them fail)

- [X] T006 [P] [US1] Create `backend/tests/test_menus.py`: create with and without parent; `description` blank or over 200 is 422, `notes` over 2000 is 422; `url` accepts "a path starting with a single `/` or an `http://` or `https://` address", rejects `javascript:`, `data:`, `//host`, whitespace, over 2000; `position` outside 0 to 1000000 is 422, default is one more than the highest among siblings; tree is depth first, siblings by `position` then id; update changes only the fields sent, `parentId`, `notes`, `url` accept null, `description` and `position` do not; moving under itself or a descendant is 409; an 11th level is 409, also when moving a subtree; deleting an item with children is 409; item 1001 is 409; item or parent of another tenant or customer is 404; read scope cannot change; identity `admin` members can
- [X] T007 [P] [US1] In `backend/tests/test_events.py` cover `menu-item.created`, `menu-item.updated` (none when nothing changes) and `menu-item.deleted`, without `notes`
- [X] T008 [P] [US1] In `backend/tests/test_mcp.py` add `createMenuItem`, `listMenuItems`, `getMenuItem`, `updateMenuItem`, `deleteMenuItem` to the expected tools
- [X] T009 [P] [US1] In `backend/tests/test_installation.py` check that purge removes only that tenant's menu items, parents and children included

### Contracts

- [X] T010 [P] [US1] Add those five operations to `api/openapi.yaml` as in `specs/007-role-menus/contracts/api.md`; the item is `id`, `parentId` nullable, `description`, `notes` nullable, `url` nullable, `position`, `roleIds`
- [X] T011 [P] [US1] Add `events/menu-item.created.json`, `menu-item.updated.json` (`menuItemId`, `parentId`, `description`, `url`, `position`, `roleIds`) and `menu-item.deleted.json` (`menuItemId`), and declare them in `events/asyncapi.yaml` and `component.yaml`

### Implementation

- [X] T012 [US1] In `backend/necsora_identity/menus.py` implement the tree rules: get an item of the tenant or 404, depth-first ordering, create with limit and default position, move with cycle and depth checks, delete only without children, the three events; create, move and delete call `lock_tenant` (as `inheritance.add` does) before checking
- [X] T013 [US1] In `backend/necsora_identity/api/menus.py` implement the five operations, with URL and length validation; use `model_fields_set` to tell an omitted field from null

**Checkpoint**: US1 works; `make test` is green.

---

## Phase 4: User Story 2 - See my menu (P1) 🎯 MVP

**Goal**: give roles to items and return the menu of a user or agent.

**Independent test**: give two items different roles, one of them to a person, and check their menu.

### Tests (write first, see them fail)

- [X] T014 [P] [US2] In `backend/tests/test_menus.py` cover: adding a role of the tenant is safe to repeat, another tenant's role is 404; menu of a user and of an agent with the role given directly, through a group, an inherited group and a valid profile; expired group or profile gives nothing; any one of two roles is enough; ancestors are returned with `accessible: false` and no `url`; no `notes`; item without role and without visible descendants is absent; identity `admin` membership alone adds nothing; agent scopes do not restrict; deactivated user or revoked agent gets an empty list; a group or unknown subject is 404
- [X] T015 [P] [US2] In `backend/tests/test_events.py` cover `menu-item.updated` with `roleIds` on adding a role, none on a repeated request
- [X] T016 [P] [US2] Add `addMenuItemRole` and `getSubjectMenu` to `api/openapi.yaml` (menu entry: `id`, `parentId`, `description`, `url` nullable, `position`, `accessible`) and to the expected tools in `backend/tests/test_mcp.py`

### Implementation

- [X] T017 [US2] In `backend/necsora_identity/menus.py` implement adding a role and the subject menu: roles from `permissions.role_sources` with the groups of `inheritance.valid_groups_of`, visible items plus all ancestors, loading items and item roles with one query each
- [X] T018 [US2] In `backend/necsora_identity/api/menus.py` implement `addMenuItemRole` and `getSubjectMenu` (`GET /subjects/{subjectId}/menu`)

**Checkpoint**: US1 and US2 work.

---

## Phase 5: User Story 3 - Change who sees an item (P2)

**Goal**: remove roles from items, also when a role is deleted.

**Independent test**: replace the role of an item and check the menus of both holders.

- [X] T019 [P] [US3] In `backend/tests/test_menus.py` cover: removing is safe to repeat; the next menu follows the change, also when an assignment is taken away; deleting a role leaves the item without it; a predefined role withdrawn by its module stays on the item
- [X] T020 [P] [US3] In `backend/tests/test_events.py` cover `menu-item.updated` on removing a role and on deleting a role
- [X] T021 [P] [US3] Add `removeMenuItemRole` to `api/openapi.yaml` and to the expected tools in `backend/tests/test_mcp.py`
- [X] T022 [US3] Implement `removeMenuItemRole` in `backend/necsora_identity/menus.py` and `backend/necsora_identity/api/menus.py`
- [X] T023 [US3] In `backend/necsora_identity/permissions.py` (`delete_role`) remove the role from every menu item and publish `menu-item.updated` for each

**Checkpoint**: all stories work.

---

## Phase 6: Polish

- [X] T024 [P] Document menus in `README.md` (what it does, operations, events) and `component.yaml` (`agent.summary`)
- [X] T025 Release version 0.12.0: `backend/pyproject.toml`, `component.yaml` (version and image), `api/openapi.yaml`, `events/asyncapi.yaml`, `README.md` (status and `^0.12`), `CHANGELOG.md`
- [X] T026 Run `make test`, `make lint` and the scenarios of `specs/007-role-menus/quickstart.md`
- [X] T027 On PostgreSQL, measure the menu of a person with 500 items (goal: under 1 second) and record it in `specs/007-role-menus/quickstart.md`

---

## Dependencies and order

- Phase 1 → Phase 2 → US1 → US2 → US3 → Polish.
- US2 needs the items of US1; US3 removes the roles that US2 adds.
- Feature 008 needs all of this one.

## Parallel examples

- **US1**: T006 to T009 together; T010 and T011 together.
- **US2**: T014 to T016 together.
- **US3**: T019 to T021 together.

## Implementation strategy

MVP: phases 1 to 4 (a tree without the menu by role delivers little); then US3 and one release.
Commit after each task or logical group.
