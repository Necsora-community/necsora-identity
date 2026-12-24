---
description: "Task list for group inheritance"
---

# Tasks: Group inheritance

**Input**: `specs/006-group-inheritance/`: [plan.md](plan.md), [spec.md](spec.md),
[research.md](research.md), [data-model.md](data-model.md), [contracts/](contracts/),
[quickstart.md](quickstart.md)

**Tests**: included, written before the code they test.

## Format: `[ID] [P?] [Story] Description`

---

## Phase 1: Setup

- [X] T001 Confirm that specs 001 to 005 are implemented (`backend/necsora_identity/groups.py`, `permissions.py`, migration `0010` applied) and that `make test && make lint` are green; stop if not

---

## Phase 2: Foundational (blocks all stories)

- [X] T002 Add `GroupInheritance` (table `group_inheritances`) to `backend/necsora_identity/models.py`: `customer_id`, `tenant_id` String(64); `group_id` String(26) "the inheriting group"; `inherited_group_id` String(26) "the inherited group"; `created_at` UTC; "Primary key: `customer_id, tenant_id, group_id, inherited_group_id`"; "Index: `customer_id, tenant_id, inherited_group_id`"
- [X] T003 Add `backend/necsora_identity/migrations/versions/0011_group_inheritances.py` (down_revision `0010`, with downgrade) and expect the table and version `0011` in `backend/tests/test_migrations.py`
- [X] T004 Create `backend/necsora_identity/inheritance.py` (no HTTP code) that loads a tenant's relations and group validity
- [X] T005 In `backend/necsora_identity/installation.py` purge the relations before the groups, and check it in `backend/tests/test_installation.py`

**Checkpoint**: migrations apply, existing tests pass.

---

## Phase 3: User Story 1 - Make a group inherit from another (P1) 🎯 MVP

**Goal**: members of A are members of B, with B's roles and profiles, and not the other way round.

**Independent test**: create the relation, add one person to A and one to B, check both lists.

### Tests (write first, see them fail)

- [X] T006 [P] [US1] Create `backend/tests/test_group_inheritance.py`: one-way inheritance for users and agents, also for existing members; chains and several parents; self, cycle and an 11th relation in a chain are 409, also when joining two chains; other tenant is 404; an inheriting or intermediate group not valid passes nothing; an inherited group not valid still lists them, is not among their groups and passes nothing on; removal or relation deletion ends the membership unless direct or by another path; roles, profiles and module `admin` apply to inherited members; an inherited member of identity's `admin` can administer; deleting a group drops its relations
- [X] T007 [P] [US1] In `backend/tests/test_events.py` cover `group-inheritance.created` and `deleted` (also on group deletion), none on repetition or per inherited member, none on purge
- [X] T008 [P] [US1] In `backend/tests/test_mcp.py` add `addInheritedGroup`, `removeInheritedGroup`, `listInheritedGroups`, `listInheritingGroups` to the expected tools

### Contracts

- [X] T009 [P] [US1] Add those four operations to `api/openapi.yaml` as in `specs/006-group-inheritance/contracts/api.md`
- [X] T010 [P] [US1] Add `events/group-inheritance.created.json` and `deleted.json` (`groupId`, `inheritedGroupId`, both required), and declare them in `events/asyncapi.yaml` and `component.yaml`

### Implementation

- [X] T011 [US1] In `backend/necsora_identity/inheritance.py` add and remove relations: reject "A = B, if B already reaches A, or if (longest chain ending at A) + 1 + (longest chain starting at B) exceeds 10", ignoring validity; on PostgreSQL take `pg_advisory_xact_lock` on customer and tenant first; publish `group-inheritance.created` and `group-inheritance.deleted` in the same transaction, only when something changes
- [X] T012 [US1] In `backend/necsora_identity/inheritance.py` compute members of a group and groups of a member on a date: an invalid group neither starts nor passes a membership; the receiving group still lists its members; each member or group appears once, also across pages
- [X] T013 [US1] In `backend/necsora_identity/api/groups.py` implement the four operations, with the administration dependencies of `api/common.py`
- [X] T014 [US1] Use the computation of T012 in `backend/necsora_identity/groups.py`, so that member lists, permission checks (`permissions.py`) and the identity `admin` test (`api/common.py`) include inherited members
- [X] T015 [US1] In `backend/necsora_identity/api/groups.py` drop a deleted group's relations, publishing `group-inheritance.deleted` for each

**Checkpoint**: US1 works; `make test` is green.

---

## Phase 4: User Story 2 - Understand where a membership comes from (P2)

**Goal**: administrators tell direct from inherited members and see the group of origin.

**Independent test**: list the members of B with one direct and one inherited member.

- [X] T016 [P] [US2] In `backend/tests/test_group_inheritance.py` cover: `direct` and `viaGroupIds` in members and in groups of a member; one item per member or group across pages; removing an inherited-only member is 409 naming the origin; adding an inherited member records the direct membership, which stays; removing it from a member also inherited leaves them in
- [X] T017 [P] [US2] In `api/openapi.yaml` add `direct` and `viaGroupIds` to the items of `listGroupMembers` and `listMemberGroups`, and the 409 of `removeGroupMember`
- [X] T018 [US2] In `backend/necsora_identity/inheritance.py` return the origins: the groups with the direct addition
- [X] T019 [US2] In `backend/necsora_identity/api/groups.py` return `direct` and `viaGroupIds`, and answer 409 to removing an inherited-only member

**Checkpoint**: both stories work.

---

## Phase 5: Polish

- [X] T020 [P] Document inheritance in `README.md` and `component.yaml` (`agent.summary`)
- [X] T021 Release the next minor version: `backend/pyproject.toml`, `component.yaml`, `api/openapi.yaml`, `events/asyncapi.yaml`, `README.md`, `CHANGELOG.md`
- [X] T022 Run `make test`, `make lint` and the scenarios of `specs/006-group-inheritance/quickstart.md`
- [X] T023 On PostgreSQL, measure with 10,000 members at the bottom of a 10-level chain (goal: p95 under 200 ms) and record it in `specs/006-group-inheritance/quickstart.md`, and check that two concurrent requests creating opposite relations leave only one (the other gets 409)

---

## Dependencies and order

- 001 to 005 implemented → Phase 1 → Phase 2 → US1 → US2 → Polish.
- US2 adds origins to the memberships that US1 computes.

## Parallel examples

- **US1**: T006, T007, T008 together; T009 and T010 together.
- **US2**: T016 and T017.

## Implementation strategy

MVP: phases 1 to 3. Do not release without US2: an inherited member could not be told apart or
traced to where to remove them. Commit after each task or logical group.
