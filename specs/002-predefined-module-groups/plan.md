# Implementation Plan: Predefined module groups

**Branch**: `002-predefined-module-groups` | **Date**: 2026-12-23 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/002-predefined-module-groups/spec.md`

## Summary

A module that needs identity says so with `requires`, which necsora-core already checks at
installation. In its `on_install` hook it sends identity the groups it needs in that tenant, and
identity creates them as predefined: nobody can rename or delete them until the module withdraws
them. Nothing is global. See [research.md](research.md).

## Technical Context

**Language/Version**: Python 3.12+

**Primary Dependencies**: FastAPI and necsora-core 0.7.0, SQLAlchemy 2, Alembic. No new dependency.

**Storage**: PostgreSQL (schema `necsora_identity`); SQLite in tests and local development

**Testing**: pytest (API, events, MCP, migrations, Schemathesis contract)

**Target Platform**: Linux server, container

**Project Type**: web service (REST and MCP)

**Performance Goals**: those of 001; group operations do no extra work

**Constraints**: declarations are changed only with `necsora-identity:setup`; no member is lost
(SC-003)

**Scale/Scope**: tens of modules per tenant, a few groups each

## Constitution Check

`.specify/memory/constitution.md` is still the unfilled template: there are no principles to
check against, before or after design. No gate applies.

The repository's own conventions are followed: `api/openapi.yaml` is the source of truth, events
go through the outbox, every API operation is also an MCP tool, repository content is in English.

## Project Structure

### Documentation (this feature)

```text
specs/002-predefined-module-groups/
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
api/openapi.yaml                 # setup operations, group fields
events/group.*.json              # module of the group
events/asyncapi.yaml
component.yaml                   # new scope necsora-identity:setup
README.md, CHANGELOG.md
backend/necsora_identity/
├── modules.py                   # new: creation and withdrawal of predefined groups
├── api/modules.py               # new: router, behind the installation check
├── api/groups.py                # protect predefined groups
├── models.py                    # Group.module
├── main.py
└── migrations/versions/0007_module_groups.py
backend/tests/test_module_groups.py
```

**Structure Decision**: the existing single backend; the rules in `modules.py`, without HTTP code,
so that spec 004 can add `admin` and `users` when a module is set up.

## What a module does

This repository does not contain the modules. Each one that needs groups:

1. declares `requires={"necsora-identity": "^0.6"}` (also `requires.components` in its manifest);
2. in `on_install`, calls `setUpModuleGroups` with a token holding `necsora-identity:setup` for the
   customer; a failure aborts its installation;
3. in `on_purge`, calls `removeModuleGroups`, and also when uninstalled.

`on_install` also runs on upgrade and reinstall, so the call is safe to repeat. `on_uninstall` and
`on_purge` receive no list of installed modules and can fail if identity is closed first: the
application uninstalls in reverse order, which necsora-core enforces.

## Risks

- `necsora-identity:setup` must go to module tokens only, not to tenant administrators (FR-006).
  How the catalog grants it has not been checked.
- A module with this scope could change another module's groups: the call does not prove which
  module is calling. Accepted while only installed modules hold it.

## Complexity Tracking

No violations.
