---
description: "Task list for groups of users and agents"
---

# Tasks: Groups of users and agents

**Input**: `specs/001-user-agent-groups/`: [plan.md](plan.md), [spec.md](spec.md),
[research.md](research.md), [data-model.md](data-model.md), [contracts/](contracts/),
[quickstart.md](quickstart.md)

**Tests**: included, written before the code they test: the plan lists them and the repository
fails the build when the API and `api/openapi.yaml` diverge.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel with the other [P] tasks of the same block (different files)
- **[Story]**: the user story of spec.md

---

## Phase 1: Setup

- [ ] T001 Run `make install && make test && make lint` and confirm the starting point is green (targets in `Makefile`)

---

## Phase 2: Foundational (blocks all stories)

- [ ] T002 Move `CamelModel`, `CanRead`, `CanAdmin`, `SessionDep`, `BusDep`, `get_bus`, `EVENT`, `Id`, `Limit`, `Cursor`, `_now`, `_in_tenant` and `_page` from `backend/necsora_identity/api/identity.py` to the new `backend/necsora_identity/api/common.py`; let `_page` take the name of the attribute used as next cursor (default `id`); no behaviour change, tests stay green
- [ ] T003 Add `Group` (table `groups`) and `GroupMember` (table `group_members`) to `backend/necsora_identity/models.py`. `groups`: `id` String(26) "ULID, primary key, never reused"; `customer_id`, `tenant_id` String(64); `name` String(100) "required"; `name_key` String(300) "case-folded name; unique with customer and tenant"; `valid_from` Date "defaults to the day of creation"; `valid_to` Date nullable "not before `valid_from`"; `created_at` UTCDateTime. `group_members`: `group_id` String(26) "references `groups.id`"; `member_id` String(26); `member_type` String(5) "`user` or `agent`"; `customer_id`, `tenant_id` String(64); `added_at` UTCDateTime; "Primary key `group_id, member_id`; index `customer_id, tenant_id, member_id, group_id`"
- [ ] T004 Add `backend/necsora_identity/migrations/versions/0006_groups.py` (revision `0006`, down_revision `0005`, with downgrade) matching T003, and in `backend/tests/test_migrations.py` expect tables `groups` and `group_members` and version `0006`
- [ ] T005 Create `backend/necsora_identity/api/groups.py` with `router = APIRouter(prefix="/tenants/{tenantId}")`, and include it in `backend/necsora_identity/main.py` under `/v1` with `dependencies=[Depends(installation.require)]`

**Checkpoint**: migrations apply, existing tests pass.

---

## Phase 3: User Story 1 - Create a group and manage its members (P1) 🎯 MVP

**Goal**: an administrator creates a group, adds and removes users and agents, sees its members.

**Independent test**: create a group, add a user and an agent, list the members, remove one.

### Tests (write first, see them fail)

- [ ] T006 [P] [US1] Create `backend/tests/test_groups.py`: create (201; `validFrom` defaults to today UTC); name of 0 or 101 characters is 422; same name in another case is 409, in another tenant 201; end before start is 422; add a user and an agent and list them with `memberType`; adding again is 200 with no change; removing twice is 204; deactivated user or revoked agent is 409; group or member of another tenant or customer is 404; read scope cannot change (403); deactivating a user removes them and their agents from all groups; revoking an agent removes it
- [ ] T007 [P] [US1] In `backend/tests/test_events.py` cover `group.created`, `group.member-added` and `group.member-removed` (by request, deactivation and revocation), no event on a repeated request, and data matching `events/group.*.json`
- [ ] T008 [P] [US1] In `backend/tests/test_installation.py` check that `purge=true` deletes the tenant's groups and memberships and no other tenant's
- [ ] T009 [P] [US1] In `backend/tests/test_mcp.py` add `createGroup`, `listGroups`, `getGroup`, `addGroupMember`, `removeGroupMember`, `listGroupMembers` to the expected tools

### Contracts

- [ ] T010 [P] [US1] Add those six operations and their schemas to `api/openapi.yaml` as in `specs/001-user-agent-groups/contracts/api.md`, with every response code they can return
- [ ] T011 [P] [US1] Add `events/group.created.json` (`groupId`, `name`, `validFrom`, `validTo` nullable, all required), `events/group.member-added.json` and `events/group.member-removed.json` (`groupId`, `memberId`, `memberType` `user` or `agent`, all required), and declare them in `events/asyncapi.yaml` and in `provides.events` of `component.yaml`

### Implementation

- [ ] T012 [US1] Create `backend/necsora_identity/groups.py` (no HTTP code): add a member, locking the user or agent row with `FOR UPDATE` and accepting only an active one of the same tenant; remove a member; remove all memberships of a member; publish an event only when something changes
- [ ] T013 [US1] In `backend/necsora_identity/api/groups.py` implement `createGroup` (name 1 to 100 characters, case-folded into `name_key`, unique violation answered 409; `validFrom` default today UTC; end before start 422), `listGroups` (optional `name`, expired groups included, cursor pagination) and `getGroup` (404 outside the tenant)
- [ ] T014 [US1] In `backend/necsora_identity/api/groups.py` implement `addGroupMember` (200, safe to repeat, also under concurrent requests), `removeGroupMember` (204, safe to repeat) and `listGroupMembers` (all members whether the group is valid or not, cursor on `member_id`), using `groups.py`
- [ ] T015 [US1] In `backend/necsora_identity/api/identity.py` make `deactivate_user` and `_revoke` lock the row and remove the memberships through `groups.py` in the same transaction
- [ ] T016 [US1] In `backend/necsora_identity/installation.py` purge in the order memberships, groups, agents, users

**Checkpoint**: US1 works on its own; `make test` is green.

---

## Phase 4: User Story 2 - Know the groups of a person or an agent (P2)

**Goal**: an application asks which groups a user or an agent belongs to.

**Independent test**: put a member in two groups and check that both are returned.

- [ ] T017 [P] [US2] In `backend/tests/test_groups.py` cover: two groups returned; agent in no group gives an empty list; expired and not yet valid groups left out; a group starting and ending today is included; unknown member or another tenant's is 404
- [ ] T018 [P] [US2] Add `listMemberGroups` to `api/openapi.yaml` and to the expected tools in `backend/tests/test_mcp.py`
- [ ] T019 [US2] In `backend/necsora_identity/groups.py` add the query for the groups of a member valid on a date ("`valid_from <= D` and (`valid_to` is empty or `D <= valid_to`)")
- [ ] T020 [US2] In `backend/necsora_identity/api/groups.py` implement `GET /members/{memberId}/groups` (`listMemberGroups`), paginated on group id

**Checkpoint**: US1 and US2 work.

---

## Phase 5: User Story 3 - Rename and delete a group (P3)

**Goal**: an administrator corrects the name or dates of a group, or deletes it.

**Independent test**: rename a group, delete it, check that its members still exist.

- [ ] T021 [P] [US3] In `backend/tests/test_groups.py` cover: rename keeps members; rename to a used name is 409, changing only the case of its own name is allowed; dates can change; `"validTo": null` removes the end; end before start against the stored start is 422; delete is 204, then 404, users and agents unchanged
- [ ] T022 [P] [US3] In `backend/tests/test_events.py` cover `group.updated` (none when nothing changes) and `group.deleted` (no `member-removed` for its members)
- [ ] T023 [P] [US3] Add `updateGroup` and `deleteGroup` to `api/openapi.yaml` and to the expected tools in `backend/tests/test_mcp.py`
- [ ] T024 [P] [US3] Add `events/group.updated.json` (`groupId`, `name`, `validFrom`, `validTo` nullable) and `events/group.deleted.json` (`groupId`), and declare them in `events/asyncapi.yaml` and `component.yaml`
- [ ] T025 [US3] In `backend/necsora_identity/api/groups.py` implement `updateGroup` (`name`, `validFrom`, `validTo`; only fields sent change; `name` and `validFrom` cannot be null) and `deleteGroup` (deletes memberships, then the group; publishes only `group.deleted`)

**Checkpoint**: all stories work.

---

## Phase 6: Polish

- [ ] T026 [P] Document groups, operations and events in `README.md`, and mention groups in `agent.summary` of `component.yaml`
- [ ] T027 Release 0.5.0: version in `backend/pyproject.toml`, `component.yaml` (version and image), `api/openapi.yaml`, event catalogue version in `events/asyncapi.yaml`, status and `^0.5` in `README.md`, entry in `CHANGELOG.md`
- [ ] T028 Run `make test`, `make lint` and the scenarios of `specs/001-user-agent-groups/quickstart.md`
- [ ] T029 On PostgreSQL, measure one page of members and the groups of a member with 10,000 members (goal: p95 under 200 ms) and record the result in `specs/001-user-agent-groups/quickstart.md`

---

## Dependencies and order

- Phase 1 → Phase 2 → US1 → US2 and US3 (independent of each other) → Polish.
- US2 and US3 need groups and members from US1.
- Within a story: tests and contracts, then `groups.py`, then the router.
- US2 and US3 touch the same files: in parallel only on separate branches.
- T027 comes after T026 (both edit `README.md` and `component.yaml`).

## Parallel examples

- **US1**: T006, T007, T008, T009 together; T010 and T011 together.
- **US2**: T017 and T018.
- **US3**: T021, T022, T023, T024 (T023 and T024 touch no common file).

## Implementation strategy

MVP: phases 1 to 3. Stop, validate US1, then add US2 and US3 one at a time, each leaving
`make test` green. Release after all three.

## Notes

- Commit after each task or logical group.
- Contract tests fail between adding an operation to `api/openapi.yaml` and implementing it: that
  is the expected red step.
