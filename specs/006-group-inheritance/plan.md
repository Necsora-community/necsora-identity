# Implementation Plan: Group inheritance

**Branch**: `006-group-inheritance` | **Date**: 2026-12-23 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/006-group-inheritance/spec.md`

## Summary

A tenant administrator can make one group inherit from another. Only the relations are stored;
inherited memberships are computed when they are read, so they follow additions, removals,
relations and validity dates with nothing to keep in step. See [research.md](research.md).

## Prerequisites (not implemented yet)

Specs 001 to 005 have a specification but no plan and no code. This feature cannot be
implemented before:

| Needed | From | Used for |
|---|---|---|
| Groups with validity dates, direct memberships of users and agents, their operations | 001 | everything here |
| Permission resolution through groups | 003 | FR-006 |
| Predefined groups and `admin` / `users` of modules | 002, 004 | relations involving them; `admin` members as administrators |
| Profiles assigned to groups | 005 | FR-006 |

What this plan assumes about them is listed in [data-model.md](data-model.md#assumed-from-001).
If their plans choose otherwise, revise this one.

## Technical Context

**Language/Version**: Python 3.12+

**Primary Dependencies**: FastAPI and necsora-core 0.7.0 (app, auth, events, MCP, installation),
SQLAlchemy 2, Alembic. No new dependency.

**Storage**: PostgreSQL (schema `necsora_identity`); SQLite in tests and local development

**Testing**: pytest (API, events, MCP, migrations, contract)

**Target Platform**: Linux server, container

**Project Type**: web service (REST and MCP)

**Performance Goals**: proposed here, the spec gives no time: with 10,000 members in a group and a
chain of 10 levels, p95 under 200 ms for one page of members, the groups of a member and one
permission check, on PostgreSQL

**Constraints**: chain of at most 10 relations; no cycles; isolation by customer and tenant

**Scale/Scope**: 10,000 members per group, direct and inherited (SC-004)

## Constitution Check

`.specify/memory/constitution.md` is still the unfilled template: there are no principles to
check against, before or after design. No gate applies.

The repository's own conventions are followed: `api/openapi.yaml` is the source of truth, events
go through the outbox, every API operation is also an MCP tool, repository content is in English.

## Project Structure

### Documentation (this feature)

```text
specs/006-group-inheritance/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── api.md
│   └── events.md
└── tasks.md             # created by /speckit-tasks
```

### Source Code (repository root)

```text
api/openapi.yaml                      # new operations, origin fields
events/asyncapi.yaml                  # two new events
events/group-inheritance.created.json
events/group-inheritance.deleted.json
component.yaml                        # declare the events
backend/necsora_identity/
├── inheritance.py                    # new: graph rules and effective memberships
├── models.py                         # GroupInheritance
├── installation.py                   # purge relations
├── api/identity.py                   # or the groups router that 001 introduces
└── migrations/versions/              # next free revision
backend/tests/test_group_inheritance.py
```

**Structure Decision**: the existing single backend. The rules live in one module without HTTP
code, so that member lists (001) and permission checks (003) use the same computation.

## Complexity Tracking

No violations.
