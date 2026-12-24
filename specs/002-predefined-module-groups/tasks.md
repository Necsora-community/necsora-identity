---
description: "Task list for predefined module groups"
---

# Tasks: Predefined module groups

**Input**: `specs/002-predefined-module-groups/`: [plan.md](plan.md), [spec.md](spec.md),
[research.md](research.md), [data-model.md](data-model.md), [contracts/](contracts/),
[quickstart.md](quickstart.md)

**Tests**: included, written before the code they test.

## Format: `[ID] [P?] [Story] Description`

---

## Phase 1: Setup

- [X] T001 Confirm that spec 001 is implemented (`backend/necsora_identity/groups.py` exists, migration `0006` applied) and that `make test && make lint` are green; stop if not

---

## Phase 2: Foundational (blocks all stories)

- [X] T002 Add `Group.module` String(64) to `backend/necsora_identity/models.py`: "not null, `''` for ordinary groups; `^[a-z][a-z0-9]*(-[a-z0-9]+)*$` otherwise"; the unique constraint becomes `customer_id, tenant_id, module, name_key`
- [X] T003 Add `backend/necsora_identity/migrations/versions/0007_module_groups.py` (down_revision `0006`, batch mode for SQLite, existing rows get `''`, with downgrade) and in `backend/tests/test_migrations.py` expect version `0007` and that existing groups survive
- [X] T004 Create `backend/necsora_identity/modules.py` (no HTTP code) and `backend/necsora_identity/api/modules.py` with a router under `/tenants/{tenantId}`, included in `backend/necsora_identity/main.py` behind `installation.require`
- [X] T005 Declare the scope `necsora-identity:setup` in `component.yaml`, add `auth.SETUP` in `backend/tests/conftest.py`, and send it too in `backend/tests/test_api_fuzz.py`

**Checkpoint**: migrations apply, existing tests pass.

---

## Phase 3: User Story 1 - Find the predefined groups ready to use (P1) 🎯 MVP

**Goal**: a module's setup creates its groups in the tenant; administrators manage their members.

**Independent test**: set up a module that declares a group, find it and add a member.

### Tests (write first, see them fail)

- [X] T006 [P] [US1] Create `backend/tests/test_module_groups.py`: setup creates the groups with `module` and `predefined: true`, in that tenant only; repeating it changes nothing and keeps members; two modules with one name give two groups; a tenant's own group of that name stays distinct; names differing only in case and invalid module or group names are 422; only `necsora-identity:admin` is 403; uninstalled identity is 409; members are added and removed as in any group
- [X] T007 [P] [US1] In `backend/tests/test_events.py` cover `group.created` with `module` for a setup, none on repetition, and `module: null` for ordinary groups
- [X] T008 [P] [US1] In `backend/tests/test_mcp.py` add `setUpModuleGroups` to the expected tools
- [X] T009 [P] [US1] In `backend/tests/test_installation.py` check that purge deletes predefined groups and that a new setup creates them empty

### Contracts

- [X] T010 [P] [US1] In `api/openapi.yaml` add `PUT /v1/tenants/{tenantId}/modules/{module}/groups` (`setUpModuleGroups`, body `groups`: full list, possibly empty) with every response code, and `module` (string or null) and `predefined` to Group
- [X] T011 [P] [US1] Add the required `module` (string or null) to `events/group.created.json` and `events/group.updated.json`, and update `events/asyncapi.yaml`

### Implementation

- [X] T012 [US1] In `backend/necsora_identity/modules.py` create the missing predefined groups of a module in a tenant (`valid_from` today, no `valid_to`), reading the existing group on a unique violation, one `group.created` each
- [X] T013 [US1] In `backend/necsora_identity/api/modules.py` implement `setUpModuleGroups`: scope `necsora-identity:setup` with a customer tenant, group names 1 to 100 characters, answer the module's groups
- [X] T014 [US1] In `backend/necsora_identity/api/groups.py` return `module` and `predefined`, publish `module` in group events, and let `listGroups?name=` return several groups

**Checkpoint**: US1 works; `make test` is green.

---

## Phase 4: User Story 2 - Predefined groups are protected (P2)

**Goal**: nobody can delete or rename a predefined group; a withdrawn one becomes ordinary.

**Independent test**: try to delete and rename a predefined group.

- [X] T015 [P] [US2] In `backend/tests/test_module_groups.py` cover: rename, date change and delete are 409 naming the module; a group left out of the setup, or all on removal, becomes `<name> (<module>)`, shortened to 100 characters, with ` 2` if taken, keeps its members and can be changed; removal is safe to repeat; declaring again creates a new empty group
- [X] T016 [P] [US2] In `backend/tests/test_events.py` cover `group.updated` for each withdrawn group
- [X] T017 [P] [US2] Add `removeModuleGroups` to `api/openapi.yaml` and to the expected tools in `backend/tests/test_mcp.py`, and the 409 of `updateGroup` and `deleteGroup`
- [X] T018 [US2] In `backend/necsora_identity/modules.py` make withdrawn groups ordinary as in T015
- [X] T019 [US2] In `backend/necsora_identity/api/modules.py` implement `DELETE /modules/{module}/groups` (`removeModuleGroups`, 204)
- [X] T020 [US2] In `backend/necsora_identity/api/groups.py` answer 409 to `updateGroup` and `deleteGroup` on a predefined group

**Checkpoint**: both stories work.

---

## Phase 5: Polish

- [X] T021 [P] Document in `README.md` and `component.yaml` (`agent.summary`) what a module does in `on_install`, `on_uninstall` and `on_purge` (see [plan.md](plan.md#what-a-module-does)), and that the setup scope is for module tokens only
- [X] T022 Release the next minor version: `backend/pyproject.toml`, `component.yaml`, `api/openapi.yaml`, `events/asyncapi.yaml`, `README.md`, `CHANGELOG.md`
- [X] T023 Run `make test`, `make lint` and the scenarios of `specs/002-predefined-module-groups/quickstart.md`

---

## Dependencies and order

- 001 implemented → Phase 1 → Phase 2 → US1 → US2 → Polish.
- US2 protects and withdraws the groups that US1 creates.
- Within a story: tests and contracts, then `modules.py`, then the routers.

## Parallel examples

- **US1**: T006 to T009 together; T010 and T011 together.
- **US2**: T015, T016 and T017.

## Implementation strategy

MVP: phases 1 to 3. Do not release without US2: unprotected groups can be deleted. Commit after
each task or logical group.
