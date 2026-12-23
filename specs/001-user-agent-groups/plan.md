# Implementation Plan: Groups of users and agents

**Branch**: `001-user-agent-groups` | **Date**: 2026-12-23 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/001-user-agent-groups/spec.md`

## Summary

A tenant gets groups that contain users and agents, with validity dates. Two new tables, nine
operations, five events. Groups grant nothing yet: permissions arrive with spec 003, so existing
applications do not change (SC-004). See [research.md](research.md).

## Technical Context

**Language/Version**: Python 3.12+

**Primary Dependencies**: FastAPI and necsora-core 0.7.0 (app, auth, events, MCP, installation),
SQLAlchemy 2, Alembic. No new dependency.

**Storage**: PostgreSQL (schema `necsora_identity`); SQLite in tests and local development

**Testing**: pytest (API, events, MCP, migrations, Schemathesis contract)

**Target Platform**: Linux server, container

**Project Type**: web service (REST and MCP)

**Performance Goals**: proposed here, the spec gives no time: p95 under 200 ms for one page of
members and for the groups of a member, with 10,000 members in a group, on PostgreSQL

**Constraints**: isolation by customer and tenant; a member appears once per group; no
deactivated user or revoked agent in any group

**Scale/Scope**: 10,000 members per group (as in spec 006, SC-004)

## Constitution Check

`.specify/memory/constitution.md` is still the unfilled template: there are no principles to
check against, before or after design. No gate applies.

The repository's own conventions are followed: `api/openapi.yaml` is the source of truth, events
go through the outbox, every API operation is also an MCP tool, repository content is in English.

## Project Structure

### Documentation (this feature)

```text
specs/001-user-agent-groups/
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
api/openapi.yaml                 # nine operations
events/asyncapi.yaml             # five events
events/group.*.json
component.yaml                   # events, agent summary, version
README.md, CHANGELOG.md
backend/necsora_identity/
├── groups.py                    # new: membership rules, without HTTP code
├── api/common.py                # new: helpers moved out of identity.py
├── api/groups.py                # new: router
├── api/identity.py              # deactivation and revocation leave all groups
├── models.py                    # Group, GroupMember
├── installation.py              # purge
├── main.py                      # include the router, behind the installation check
└── migrations/versions/0006_groups.py
backend/tests/
├── test_groups.py               # new
└── test_mcp.py, test_events.py, test_migrations.py, test_installation.py   # extended
```

**Structure Decision**: the existing single backend. Membership rules live in `groups.py`, so that
deactivation, and later specs 003 and 006, use the same code as the group operations.

## Complexity Tracking

No violations.
