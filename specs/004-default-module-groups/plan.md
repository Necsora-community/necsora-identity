# Implementation Plan: The admin and users groups of each module

**Branch**: `004-default-module-groups` | **Date**: 2026-12-23 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/004-default-module-groups/spec.md`

## Summary

Setting up a module in a tenant always creates its predefined `admin` and `users` groups. Members
of `admin` have every permission of that module. Members of the `admin` group of
`necsora-identity` can manage groups and roles of their tenant without the token permission. No new
table or operation. See [research.md](research.md).

## Prerequisites

[001](../001-user-agent-groups/plan.md), [002](../002-predefined-module-groups/plan.md) and
[003](../003-role-permissions/plan.md) implemented; none has code yet.

## Technical Context

**Language/Version**: Python 3.12+

**Primary Dependencies**: FastAPI and necsora-core 0.7.0, SQLAlchemy 2. No new dependency.

**Storage**: PostgreSQL; SQLite in tests and local development. No migration.

**Testing**: pytest (API, permissions, installation, contract)

**Target Platform**: Linux server, container

**Project Type**: web service (REST and MCP)

**Performance Goals**: those of 003 for a permission check; an administration request without the
token permission costs at most two more queries

**Constraints**: membership of `admin` counts only in its own tenant; an agent never goes beyond
its scopes

**Scale/Scope**: two groups for each module set up in a tenant

## Constitution Check

`.specify/memory/constitution.md` is still the unfilled template: there are no principles to
check against, before or after design. No gate applies.

## Project Structure

### Documentation (this feature)

```text
specs/004-default-module-groups/
├── plan.md, research.md, data-model.md, quickstart.md
├── contracts/api.md
└── tasks.md
```

### Source Code (repository root)

```text
backend/necsora_identity/
├── modules.py          # always ensure admin and users
├── permissions.py      # admin members hold the module's permissions
├── installation.py     # identity creates its own two groups
├── api/common.py       # who may read and manage
├── api/modules.py, api/groups.py, api/roles.py
api/openapi.yaml        # source "admin-group", descriptions
backend/tests/test_default_groups.py
```

**Structure Decision**: the existing single backend. One dependency decides who may read and
manage groups and roles, so that specs 005 and 006 reuse it.

## Risks

- **A wider door.** Administration no longer depends on the token alone: whoever is added to the
  `admin` group of `necsora-identity` can give themselves any role (FR-006, as specified).
- **Never installed, no group.** A tenant that uses identity without installing it has no `admin`
  group of identity; there only the token permission administers.

## Complexity Tracking

No violations.
