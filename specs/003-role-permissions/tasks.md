---
description: "Task list for roles and permissions"
---

# Tasks: Roles and permissions

**Input**: `specs/003-role-permissions/`: [plan.md](plan.md), [spec.md](spec.md),
[research.md](research.md), [data-model.md](data-model.md), [contracts/](contracts/),
[quickstart.md](quickstart.md)

**Tests**: included, written before the code they test: the plan lists them and the repository
fails the build when the API and `api/openapi.yaml` diverge.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel with the other [P] tasks of the same block (different files)
- **[Story]**: the user story of spec.md

---

## Phase 1: Setup

- [ ] T001 Confirm that specs 001 and 002 are implemented (`backend/necsora_identity/groups.py` exists, migration `0007` applied) and that `make test && make lint` are green; stop if not

---

## Phase 2: Foundational (blocks all stories)

- [ ] T002 Add to `backend/necsora_identity/models.py`, each keyed also by `customer_id`, `tenant_id`: `permissions` (`module` String(64), `kind` "`function` or `data`", `name` String(100), `scope` String(100); key `module, kind, name`); `roles` (`id` ULID, `module` String(64) "`''` for the tenant's own", `name` String(100), `name_key` String(300), `created_at`; "unique `module, name_key`"); `role_permissions` (`role_id`, `module`, `kind`, `name`; key all four); `role_assignments` (`role_id`, `subject_id` String(26), `subject_type` "`user`, `agent` or `group`", `assigned_at`; "key `role_id, subject_id`; index on `subject_id`")
- [ ] T003 Add `backend/necsora_identity/migrations/versions/0008_roles.py` (down_revision `0007`, with downgrade) matching T002, and expect the four tables and version `0008` in `backend/tests/test_migrations.py`
- [ ] T004 Create `backend/necsora_identity/permissions.py` (no HTTP code) and `backend/necsora_identity/api/roles.py` with a router under `/tenants/{tenantId}`, included in `backend/necsora_identity/main.py` behind `installation.require`
- [ ] T005 In `backend/necsora_identity/installation.py` purge the four tables

**Checkpoint**: migrations apply, existing tests pass.

---

## Phase 3: User Story 1 - Assign a role (P1) 🎯 MVP

**Goal**: modules declare permissions and predefined roles; administrators create roles and assign
them to users, agents and groups.

**Independent test**: set up a module, create a role with one of its functions, assign it to a
user and to a group, and list the assignments.

### Tests (write first, see them fail)

- [ ] T006 [P] [US1] Create `backend/tests/test_roles.py`: setup declares permissions and predefined roles and is safe to repeat; setup without `necsora-identity:setup` is 403; a role naming an undeclared permission is 422; name of 0 or 101 characters is 422 and a used name in another case 409; a predefined and a tenant role may share a name; editing or deleting a predefined role is 409; assign and unassign users, agents and groups, safe to repeat; deactivated user or revoked agent is 409; other tenant or customer is 404; a role that is withdrawn or whose module is removed becomes `<name> (<module>)` and keeps its assignments; deactivation, revocation and group deletion drop the assignments
- [ ] T007 [P] [US1] In `backend/tests/test_events.py` cover `role.created`, `role.updated`, `role.deleted`, `role.assigned`, `role.unassigned`, none on repeated requests, data matching `events/role.*.json`
- [ ] T008 [P] [US1] In `backend/tests/test_mcp.py` add `createRole`, `listRoles`, `getRole`, `updateRole`, `deleteRole`, `assignRole`, `unassignRole`, `listRoleAssignments`, `listDeclaredPermissions`, `setUpModulePermissions`, `removeModulePermissions` to the expected tools
- [ ] T009 [P] [US1] In `backend/tests/test_installation.py` check that purge removes the tenant's roles, assignments and declarations only

### Contracts

- [ ] T010 [P] [US1] Add those eleven operations to `api/openapi.yaml` as in `specs/003-role-permissions/contracts/api.md`, with every response code
- [ ] T011 [P] [US1] Add `events/role.created.json`, `role.updated.json` (`roleId`, `name`, `module` nullable, `permissions`), `role.deleted.json` (`roleId`), `role.assigned.json`, `role.unassigned.json` (`roleId`, `subjectId`, `subjectType`), and declare them in `events/asyncapi.yaml` and `component.yaml`; add the scope `necsora-identity:setup` to `component.yaml` if 002 has not

### Implementation

- [ ] T012 [US1] In `backend/necsora_identity/permissions.py` implement module setup and removal: replace the module's declarations (`name` "`^[a-z][a-z0-9-]*$`", `scope` as agent scopes); create or update its predefined roles, which may name only its own permissions; make withdrawn ones ordinary, renamed `<name> (<module>)`, shortened to 100 characters, with ` 2`, ` 3` if taken; keep `role_permissions` of tenant roles that name a withdrawn permission
- [ ] T013 [US1] In `backend/necsora_identity/api/roles.py` implement `setUpModulePermissions`, `removeModulePermissions` (scope `necsora-identity:setup`) and `listDeclaredPermissions`
- [ ] T014 [US1] In `backend/necsora_identity/api/roles.py` implement `createRole`, `listRoles`, `getRole`, `updateRole`, `deleteRole`; a tenant role names only declared permissions; predefined roles answer 409 to update and delete
- [ ] T015 [US1] In `backend/necsora_identity/api/roles.py` implement `assignRole`, `unassignRole`, `listRoleAssignments`, finding the subject among users, agents and groups of the tenant and locking a user or agent row before assigning
- [ ] T016 [US1] In `backend/necsora_identity/api/identity.py` (deactivation, revocation) and `backend/necsora_identity/api/groups.py` (deletion) drop the subject's assignments through `permissions.py`, publishing `role.unassigned` for each

**Checkpoint**: roles can be managed and assigned; `make test` is green.

---

## Phase 4: User Story 2 - Check a permission (P2)

**Goal**: a module asks whether a user or agent has a permission.

**Independent test**: ask for the same permission for an authorised and an unauthorised subject.

- [ ] T017 [P] [US2] In `backend/tests/test_roles.py` cover: no role is `false`; direct and group role are `true`; expired or not yet valid group is `false`; agent needs role and scope; deactivated or revoked is `false`; undeclared permission is `false`; removing the assignment applies to the next check; unknown subject is 404
- [ ] T018 [P] [US2] Add `checkPermission` to `api/openapi.yaml` and to the expected tools in `backend/tests/test_mcp.py`
- [ ] T019 [US2] In `backend/necsora_identity/permissions.py` resolve: active subject, direct assignments plus those of its valid groups (from `groups.py`), declared permissions only, and for an agent only those whose `scope` it holds; no caching
- [ ] T020 [US2] In `backend/necsora_identity/api/roles.py` implement `GET /subjects/{subjectId}/permission-check` (`checkPermission`, `necsora-identity:read`)

**Checkpoint**: US1 and US2 work.

---

## Phase 5: User Story 3 - Understand why (P3)

**Goal**: an administrator sees a subject's permissions and where each comes from.

**Independent test**: give the same permission directly and through a group: both sources appear.

- [ ] T021 [P] [US3] In `backend/tests/test_roles.py` cover sources `direct` and `group` with `roleId` and `groupId`, one item per permission, pagination
- [ ] T022 [P] [US3] Add `listSubjectPermissions` to `api/openapi.yaml` and to the expected tools in `backend/tests/test_mcp.py`
- [ ] T023 [US3] Implement `GET /subjects/{subjectId}/permissions` in `backend/necsora_identity/api/roles.py`, with the sources from `permissions.py`

**Checkpoint**: all stories work.

---

## Phase 6: Remove the fixed roles (breaking, FR-012 and FR-013)

- [ ] T024 Update `backend/tests/test_identity.py` and `backend/tests/test_events.py`: users have no `role`, the last-owner test goes, `user.created` has no `role`, a request still sending `role` succeeds and ignores it
- [ ] T025 Add `backend/necsora_identity/migrations/versions/0009_drop_user_role.py` dropping `users.role` (batch mode for SQLite; downgrade restores it as `member`, old values are lost), and test in `backend/tests/test_migrations.py` that existing users survive
- [ ] T026 Remove `ROLES` and `User.role` from `backend/necsora_identity/models.py`, and `role`, its filter and the last-owner rule from `backend/necsora_identity/api/identity.py`
- [ ] T027 [P] Remove `role` from users in `api/openapi.yaml` and from `events/user.created.json`

---

## Phase 7: Polish

- [ ] T028 [P] In `README.md` and `component.yaml` (`agent.summary` and `examples`) replace the fixed roles with roles and permissions, and say that the setup scope is for modules only
- [ ] T029 Release the next minor version: `backend/pyproject.toml`, `component.yaml`, `api/openapi.yaml`, `events/asyncapi.yaml`, `README.md`, and a `CHANGELOG.md` entry that states the breaking change and that old roles are not converted
- [ ] T030 Run `make test`, `make lint` and the scenarios of `specs/003-role-permissions/quickstart.md`
- [ ] T031 On PostgreSQL, measure one permission check for a subject in 20 groups of a tenant with 100 roles (goal: p95 under 200 ms) and record it in `specs/003-role-permissions/quickstart.md`

---

## Dependencies and order

- 001 and 002 implemented → Phase 1 → Phase 2 → US1 → US2 → US3 → Phase 6 → Polish.
- US2 needs roles and assignments; US3 needs the resolution of US2.
- Phase 6 comes last so that permissions exist before the old roles go; release it with the rest.
- The `admin` group exception of FR-007 is spec 004's.

## Parallel examples

- **US1**: T006 to T009 together; T010 and T011 together.
- **US2**: T017 and T018. **US3**: T021 and T022.

## Implementation strategy

MVP: phases 1 to 4 (assigning is of no use without the check). Then US3, then remove the fixed
roles, and release once. Commit after each task or logical group.
