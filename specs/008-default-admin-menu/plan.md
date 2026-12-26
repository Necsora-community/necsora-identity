# Implementation Plan: Default admin menu

**Branch**: `008-default-admin-menu` | **Date**: 2026-12-26 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/008-default-admin-menu/spec.md`

## Summary

Installing this module in a tenant also creates a predefined role `administrator`, gives it to the
`admin` group of `necsora-identity`, and creates seven default menu items (`admin` and one for each
administration area) carrying that role. The items are marked as default and protected from the
menu operations. Installing again restores whatever is missing. See [research.md](research.md).

## Technical Context

**Language/Version**: Python 3.12+

**Primary Dependencies**: FastAPI, necsora-core (auth, events, MCP, installation), SQLAlchemy 2,
Alembic. No new dependency.

**Storage**: PostgreSQL (schema `necsora_identity`); SQLite in tests and local development

**Testing**: pytest (API, events, MCP, migrations, contract)

**Target Platform**: Linux server, container

**Project Type**: web service (REST and MCP)

**Performance Goals**: unchanged from 007 (menu of a person in under 1 second with 500 items)

**Constraints**: exactly one set of default items per tenant; isolation by customer and tenant

**Scale/Scope**: seven items, one role and one assignment per installed tenant

## Constitution Check

`.specify/memory/constitution.md` is still the unfilled template: there are no principles to
check against, before or after design. No gate applies.

The repository's own conventions are followed: `api/openapi.yaml` is the source of truth, events
go through the outbox, repository content is in English.

## Project Structure

### Documentation (this feature)

```text
specs/008-default-admin-menu/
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
api/openapi.yaml                       # MenuItemOut.predefined, descriptions of refusals
component.yaml                         # version 0.13.0
README.md, CHANGELOG.md, backend/pyproject.toml
backend/necsora_identity/
├── __init__.py                        # version, if declared there
├── installation.py                    # on_install also sets up the default menu
├── default_menu.py                    # new: the items, the role, the assignment
├── menus.py                           # refuse changes to default items
├── api/menus.py                       # the `predefined` field
├── models.py                          # MenuItem.default_key
└── migrations/versions/0013_default_menu.py
backend/tests/test_default_menu.py     # new
backend/tests/test_installation.py     # purge tests now find the defaults again
backend/tests/test_migrations.py       # head is 0013
```

**Structure Decision**: the existing single backend. The setup goes in its own module because it
needs `menus`, `permissions` and `modules`, and `permissions` already imports `menus`.

## Complexity Tracking

No violations.
