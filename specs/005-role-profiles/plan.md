# Implementation Plan: Profiles

**Branch**: `005-role-profiles` | **Date**: 2026-12-23 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/005-role-profiles/spec.md`

## Summary

A profile is a named set of roles with validity dates, assigned to users, agents and groups like a
role. The permission check of 003 adds the roles of the subject's valid profiles. Three new
tables, ten operations. See [research.md](research.md).

## Prerequisites

[001](../001-user-agent-groups/plan.md) and [003](../003-role-permissions/plan.md) implemented.
[004](../004-default-module-groups/plan.md) before it, for who may administer (004 FR-006). None
has code yet.

## Technical Context

**Language/Version**: Python 3.12+

**Primary Dependencies**: FastAPI and necsora-core 0.7.0, SQLAlchemy 2, Alembic. No new dependency.

**Storage**: PostgreSQL (schema `necsora_identity`); SQLite in tests and local development

**Testing**: pytest (API, events, MCP, migrations, Schemathesis contract)

**Target Platform**: Linux server, container

**Project Type**: web service (REST and MCP)

**Performance Goals**: the permission check stays within the goal of 003 (p95 under 200 ms) with
20 profiles of 10 roles on the subject

**Constraints**: a change applies from the next check (SC-002), so no cached answers; isolation
by customer and tenant

**Scale/Scope**: tens of profiles per tenant

## Constitution Check

`.specify/memory/constitution.md` is still the unfilled template: there are no principles to
check against, before or after design. No gate applies.

The repository's own conventions are followed: `api/openapi.yaml` is the source of truth, events
go through the outbox, every API operation is also an MCP tool, repository content is in English.

## Project Structure

### Documentation (this feature)

```text
specs/005-role-profiles/
├── plan.md, research.md, data-model.md, quickstart.md
├── contracts/api.md, contracts/events.md
└── tasks.md             # created by /speckit-tasks
```

### Source Code (repository root)

```text
api/openapi.yaml
events/profile.*.json, events/asyncapi.yaml
component.yaml, README.md, CHANGELOG.md
backend/necsora_identity/
├── permissions.py               # roles through valid profiles
├── api/profiles.py              # new
├── api/identity.py, api/groups.py   # drop assignments
├── models.py, installation.py, main.py
└── migrations/versions/0010_profiles.py
backend/tests/test_profiles.py
```

**Structure Decision**: the existing single backend; resolution stays in `permissions.py`.

## Complexity Tracking

No violations.
