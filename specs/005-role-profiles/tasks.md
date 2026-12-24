---
description: "Task list for profiles"
---

# Tasks: Profiles

**Input**: `specs/005-role-profiles/`: [plan.md](plan.md), [spec.md](spec.md),
[research.md](research.md), [data-model.md](data-model.md), [contracts/](contracts/),
[quickstart.md](quickstart.md)

**Tests**: included, written before the code they test.

## Format: `[ID] [P?] [Story] Description`

---

## Phase 1: Setup

- [X] T001 Confirm that specs 001, 003 and 004 are implemented (`backend/necsora_identity/permissions.py`, the administration dependencies of `backend/necsora_identity/api/common.py`, migration `0009` applied) and that `make test && make lint` are green; stop if not

---

## Phase 2: Foundational (blocks all stories)

- [X] T002 Add to `backend/necsora_identity/models.py`, each keyed also by `customer_id`, `tenant_id`: `profiles` (`id` ULID, `name` String(100), `name_key` String(300) "unique", `valid_from` Date, `valid_to` Date optional, `created_at`); `profile_roles` (`profile_id`, `role_id`; key both); `profile_assignments` (`profile_id`, `subject_id` String(26), `subject_type` "`user`, `agent` or `group`", `assigned_at`; "key `profile_id, subject_id`; index on `subject_id`")
- [X] T003 Add `backend/necsora_identity/migrations/versions/0010_profiles.py` (down_revision `0009`, with downgrade) and expect the three tables and version `0010` in `backend/tests/test_migrations.py`
- [X] T004 Create `backend/necsora_identity/api/profiles.py` with a router under `/tenants/{tenantId}`, included in `backend/necsora_identity/main.py` behind `installation.require`, using the group and role administration dependencies of `api/common.py`
- [X] T005 In `backend/necsora_identity/installation.py` purge the three tables before the roles

**Checkpoint**: migrations apply, existing tests pass.

---

## Phase 3: User Story 1 - Assign several roles at once (P1) 🎯 MVP

**Goal**: create a profile with roles and assign it to a user, agent or group.

**Independent test**: create a profile with two roles, assign it, check the permissions of both.

### Tests (write first, see them fail)

- [X] T006 [P] [US1] Create `backend/tests/test_profiles.py`: create (`validFrom` defaults to today); name of 0 or 101 characters is 422, used name in another case 409; end before start is 422; add roles and assign to a user, an agent and a group, safe to repeat; deactivated user or revoked agent is 409; other tenant or customer is 404; permissions of all roles, through a group too, with `profileId` in the source; expired or future profile grants nothing, a role also assigned directly still counts; a profile valid only today is valid; an agent stays within its scopes; identity `admin` members can administer
- [X] T007 [P] [US1] In `backend/tests/test_events.py` cover `profile.created`, `profile.updated` for roles, `profile.assigned`, `profile.unassigned` (also on deactivation, revocation, group deletion), none on repeated requests
- [X] T008 [P] [US1] In `backend/tests/test_mcp.py` add `createProfile`, `listProfiles`, `getProfile`, `addProfileRole`, `assignProfile`, `unassignProfile`, `listProfileAssignments` to the expected tools
- [X] T009 [P] [US1] In `backend/tests/test_installation.py` check that purge removes only that tenant's profiles

### Contracts

- [X] T010 [P] [US1] Add those seven operations to `api/openapi.yaml` as in `specs/005-role-profiles/contracts/api.md`, and `profileId` (string or null) to the permission source
- [X] T011 [P] [US1] Add `events/profile.created.json`, `profile.updated.json` (`profileId`, `name`, `validFrom`, `validTo` nullable, `roleIds`), `profile.assigned.json`, `profile.unassigned.json` (`profileId`, `subjectId`, `subjectType`), and declare them in `events/asyncapi.yaml` and `component.yaml`

### Implementation

- [X] T012 [US1] In `backend/necsora_identity/api/profiles.py` implement `createProfile`, `listProfiles` (expired included), `getProfile`, `addProfileRole` (role of the same tenant)
- [X] T013 [US1] In `backend/necsora_identity/api/profiles.py` implement `assignProfile`, `unassignProfile`, `listProfileAssignments`, locking a user or agent row before assigning
- [X] T014 [US1] In `backend/necsora_identity/permissions.py` add the roles of valid profiles ("`valid_from <= D` and (`valid_to` is empty or `D <= valid_to`)") assigned to the subject or its valid groups, with `profileId` in the source, each permission once
- [X] T015 [US1] In `backend/necsora_identity/api/identity.py` (deactivation, revocation) and `backend/necsora_identity/api/groups.py` (deletion) drop the subject's profile assignments, publishing `profile.unassigned`

**Checkpoint**: US1 works; `make test` is green.

---

## Phase 4: User Story 2 - Change a profile (P2)

**Goal**: changes to a profile reach everyone it is assigned to.

**Independent test**: remove a role from an assigned profile and check again.

- [X] T016 [P] [US2] In `backend/tests/test_profiles.py` cover: adding or removing a role applies to the next check; a role also direct stays; rename and date changes, `"validTo": null`; delete drops assignments and keeps roles; deleting a role takes it out of profiles
- [X] T017 [P] [US2] In `backend/tests/test_events.py` cover `profile.updated` (also when a role is deleted) and `profile.deleted`
- [X] T018 [P] [US2] Add `updateProfile`, `deleteProfile`, `removeProfileRole` to `api/openapi.yaml` and to the expected tools in `backend/tests/test_mcp.py`
- [X] T019 [P] [US2] Add `events/profile.deleted.json` (`profileId`) and declare it in `events/asyncapi.yaml` and `component.yaml`
- [X] T020 [US2] In `backend/necsora_identity/api/profiles.py` implement `updateProfile`, `deleteProfile`, `removeProfileRole`
- [X] T021 [US2] In `backend/necsora_identity/api/roles.py` and `backend/necsora_identity/permissions.py` (module setup), when a role is deleted take it out of every profile and publish `profile.updated`

**Checkpoint**: both stories work.

---

## Phase 5: Polish

- [X] T022 [P] Document profiles in `README.md` and `component.yaml` (`agent.summary`)
- [X] T023 Release the next minor version: `backend/pyproject.toml`, `component.yaml`, `api/openapi.yaml`, `events/asyncapi.yaml`, `README.md`, `CHANGELOG.md`
- [X] T024 Run `make test`, `make lint` and the scenarios of `specs/005-role-profiles/quickstart.md`
- [X] T025 On PostgreSQL, measure one permission check for a subject with 20 profiles of 10 roles (goal: p95 under 200 ms) and record it in `specs/005-role-profiles/quickstart.md`

---

## Dependencies and order

- 001, 003, 004 implemented → Phase 1 → Phase 2 → US1 → US2 → Polish.
- US2 changes the profiles that US1 creates.

## Parallel examples

- **US1**: T006 to T009 together; T010 and T011 together.
- **US2**: T016 to T019 together.

## Implementation strategy

MVP: phases 1 to 3; then US2 and one release. Commit after each task or logical group.
