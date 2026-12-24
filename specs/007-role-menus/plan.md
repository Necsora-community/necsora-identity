# Implementation Plan: Menus by role

**Branch**: `007-role-menus` | **Date**: 2026-12-24 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/007-role-menus/spec.md`

## Summary

Tenant administrators manage a tree of menu items and give each item zero or more roles. The menu
of a person or agent is computed on every request from the roles they hold today, plus the
ancestors needed to reach the visible items. See [research.md](research.md).

## Technical Context

**Language/Version**: Python 3.12+

**Primary Dependencies**: FastAPI, necsora-core (auth, events, MCP, installation), SQLAlchemy 2,
Alembic. No new dependency.

**Storage**: PostgreSQL (schema `necsora_identity`); SQLite in tests and local development

**Testing**: pytest (API, events, MCP, migrations, contract)

**Target Platform**: Linux server, container

**Project Type**: web service (REST and MCP)

**Performance Goals**: SC-004: with 500 items, the menu of a person in under 1 second on PostgreSQL

**Constraints**: at most 10 levels, no cycles, at most 1000 items per tenant; isolation by customer
and tenant

**Scale/Scope**: hundreds of items per tenant

## Constitution Check

`.specify/memory/constitution.md` is still the unfilled template: there are no principles to
check against, before or after design. No gate applies.

The repository's own conventions are followed: `api/openapi.yaml` is the source of truth, events
go through the outbox, every API operation is also an MCP tool, repository content is in English.

## Project Structure

### Documentation (this feature)

```text
specs/007-role-menus/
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
api/openapi.yaml                       # new operations
events/asyncapi.yaml                   # three new events
events/menu-item.{created,updated,deleted}.json
component.yaml                         # declare the events, version 0.12.0
README.md, CHANGELOG.md, backend/pyproject.toml
backend/necsora_identity/
├── menus.py                           # new: tree rules and visibility, without HTTP
├── api/menus.py                       # new router
├── main.py                            # include the router
├── models.py                          # MenuItem, MenuItemRole
├── permissions.py                     # a deleted role leaves the menu items
├── installation.py                    # purge menus
└── migrations/versions/0012_menus.py
backend/tests/test_menus.py            # plus test_mcp.py and test_migrations.py updates
```

**Structure Decision**: the existing single backend, following the split used for profiles and
inheritance (rules in a module, HTTP in a router).

## Complexity Tracking

No violations.
