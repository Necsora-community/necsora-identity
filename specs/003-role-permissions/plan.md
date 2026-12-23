# Implementation Plan: Roles and permissions

**Branch**: `003-role-permissions` | **Date**: 2026-12-23 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/003-role-permissions/spec.md`

## Summary

In each tenant a module declares, in its setup, the functions it runs and the data it shows, and
may create predefined roles. Administrators create their own roles and assign roles to users,
agents and groups. Identity answers whether a subject has a permission and why. The fixed user
roles (`owner`, `admin`, `member`, `viewer`) are removed. See [research.md](research.md).

## Prerequisites

[001, groups](../001-user-agent-groups/plan.md) and
[002, predefined groups](../002-predefined-module-groups/plan.md) first; neither has code yet. The
`admin` group exception of FR-007 comes with spec 004.

## Technical Context

**Language/Version**: Python 3.12+

**Primary Dependencies**: FastAPI and necsora-core 0.7.0, SQLAlchemy 2, Alembic. No new dependency.

**Storage**: PostgreSQL (schema `necsora_identity`); SQLite in tests and local development

**Testing**: pytest (API, events, MCP, migrations, Schemathesis contract)

**Target Platform**: Linux server, container

**Project Type**: web service (REST and MCP)

**Performance Goals**: proposed here: one permission check p95 under 200 ms on PostgreSQL for a
subject in 20 groups of a tenant with 100 roles

**Constraints**: deny by default; a change applies from the next check (FR-010), so no cached
answers; isolation by customer and tenant

**Scale/Scope**: hundreds of permissions and roles per tenant; groups up to 10,000 members

## Constitution Check

`.specify/memory/constitution.md` is still the unfilled template: there are no principles to
check against, before or after design. No gate applies.

The repository's own conventions are followed: `api/openapi.yaml` is the source of truth, events
go through the outbox, every API operation is also an MCP tool, repository content is in English.

## Project Structure

### Documentation (this feature)

```text
specs/003-role-permissions/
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
api/openapi.yaml                 # new operations; `role` removed from users
events/role.*.json, events/user.created.json, events/asyncapi.yaml
component.yaml, README.md, CHANGELOG.md
backend/necsora_identity/
├── permissions.py               # new: module declarations and resolution
├── api/roles.py                 # new: roles, assignments, checks, module setup
├── api/identity.py              # remove the fixed roles
├── models.py, installation.py, main.py
└── migrations/versions/0008_roles.py, 0009_drop_user_role.py
backend/tests/test_roles.py      # new; test_identity.py and test_events.py updated
```

**Structure Decision**: the existing single backend. All resolution goes through
`permissions.py`, which asks `groups.py` for the valid groups of a subject, so that 006 changes
one place.

## Breaking change

Removing the fixed roles (FR-012) changes the API and an event:

- `role` leaves the user bodies, the `listUsers` filter and the data of `user.created`;
- the rule that keeps an active owner goes;
- a client that still sends `role` is **silently ignored**, as unknown fields are today;
- existing roles are dropped, not converted (FR-013), and cannot be recovered after the migration.

Until roles are assigned, only holders of the token permission can administer. Release as a new
minor version (0.x) and say so in `CHANGELOG.md`.

## Complexity Tracking

No violations.
