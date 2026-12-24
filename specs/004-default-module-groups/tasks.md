---
description: "Task list for the admin and users groups of each module"
---

# Tasks: The admin and users groups of each module

**Input**: `specs/004-default-module-groups/`: [plan.md](plan.md), [spec.md](spec.md),
[research.md](research.md), [data-model.md](data-model.md), [contracts/api.md](contracts/api.md),
[quickstart.md](quickstart.md)

**Tests**: included, written before the code they test.

## Format: `[ID] [P?] [Story] Description`

---

## Phase 1: Setup

- [X] T001 Confirm that specs 001, 002 and 003 are implemented (`backend/necsora_identity/groups.py`, `modules.py`, `permissions.py`) and that `make test && make lint` are green; stop if not

## Phase 2: Foundational

No task: no new table, dependency or router.

---

## Phase 3: User Story 1 - Find admin and users for each module (P1) 🎯 MVP

**Goal**: every module set up in a tenant has `admin` and `users`; `admin` members can do
everything of that module, and identity's `admin` members can manage their tenant.

**Independent test**: set up a module with no groups, find both, add a person to `admin` and check
a permission of the module.

### Tests (write first, see them fail)

- [X] T002 [P] [US1] Create `backend/tests/test_default_groups.py`: a module with no groups gets `admin` and `users`; declaring `admin` creates no second one and leaving it out keeps it predefined; a tenant's own `admin` stays distinct; two modules have distinct pairs; rename and delete are 409; removing the module makes them `admin (<module>)` and `users (<module>)`; setup or removal for `necsora-identity` is 409
- [X] T003 [US1] In `backend/tests/test_default_groups.py` cover permissions: `admin` member is allowed every permission of the module, also one declared later, not of another module; an agent only within its scopes; `users` membership alone grants nothing
- [X] T004 [P] [US1] Create `backend/tests/test_admin_access.py`: a person in identity's `admin`, without the token scope, can read and manage groups and roles and assign themselves a role; 403 in another tenant or customer, for a token with `act`, for a deactivated user, for users and agent-client routes and for module setup
- [X] T005 [P] [US1] In `backend/tests/test_installation.py` check that `installModule` creates identity's `admin` and `users`, and repeating it creates none

### Implementation

- [X] T006 [US1] In `backend/necsora_identity/modules.py` always ensure `admin` and `users` in module setup, never withdraw them because a list omits them, and make them ordinary on removal
- [X] T007 [US1] In `backend/necsora_identity/api/modules.py` refuse setup and removal for the module `necsora-identity` with 409
- [X] T008 [US1] In `backend/necsora_identity/installation.py` add `on_install`, which ensures identity's two groups in the tenant
- [X] T009 [US1] In `backend/necsora_identity/permissions.py` give members of a valid predefined `admin` group every declared permission of its module (agents within their scopes), with source `admin-group` and `groupId`
- [X] T010 [US1] In `backend/necsora_identity/api/common.py` add the dependencies that pass with the token scope, or with a person's own token (`principal.actor is None`) whose `sub` is the `externalSubject` of an active user of the tenant in identity's `admin` group; require a customer tenant in both cases
- [X] T011 [US1] Use them on the group and role routes in `backend/necsora_identity/api/groups.py` and `backend/necsora_identity/api/roles.py`, not on module setup
- [X] T012 [P] [US1] In `api/openapi.yaml` add `admin-group` to the permission source and state in the group and role operations who may call them

**Checkpoint**: the story works; `make test` is green.

---

## Phase 4: Polish

- [X] T013 [P] Document `admin`, `users`, who may administer, and that identity must be installed to have its `admin` group, in `README.md` and `component.yaml` (`agent.summary`)
- [X] T014 Release the next minor version with a `CHANGELOG.md` entry that says tenants installed earlier must run `installModule` again: `backend/pyproject.toml`, `component.yaml`, `api/openapi.yaml`, `README.md`
- [X] T015 Run `make test`, `make lint` and the scenarios of `specs/004-default-module-groups/quickstart.md`

---

## Dependencies and order

- 001, 002, 003 implemented → T001 → tests T002 to T005 → T006 to T012 → Polish.
- T007 and T008 need T006; T011 needs T010; T009 and T010 are independent.

## Parallel example

T002, T004 and T005 together (T003 shares a file with T002).

## Implementation strategy

One story: it is the MVP. Commit after each task or logical group.
