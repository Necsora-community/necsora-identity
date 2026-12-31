# Instructions for agents

These rules are binding. The full text is in the [Necsora development standards](https://github.com/Necsora-community/necsora-core/blob/main/docs/06-development-standards.md); the behaviour of components is in the [technical conventions](https://github.com/Necsora-community/necsora-core/blob/main/docs/03-technical-conventions.md).

Before changing anything, read [`docs/06-development-standards.md`](docs/06-development-standards.md) and [`docs/03-technical-conventions.md`](docs/03-technical-conventions.md). These are copies of the documents in `necsora-core`.

## Commands

| What | Command |
|---|---|
| Install | `make install` |
| Tests | `make test` |
| Lint and format check | `make lint` |
| Format | `make format` |

## Before saying "done"

1. `make lint` and `make test` pass. If one fails or cannot be run, say so.
2. New behaviour has tests; multi-tenant code has a tenant isolation test.
3. Documentation and changelog are updated if users are affected.

## Always

- Write code, comments, commits and documentation in English.
- Follow the style of the surrounding code and choose the simplest solution.
- Use Conventional Commits, one coherent change per commit.

## Work autonomously

Carry the task through to the end. You do not need to ask before editing, adding dependencies, running commands, creating branches, committing, pushing, opening pull requests or publishing a release (version tag and images) once tests and CI pass, then updating what depends on it. If a detail is ambiguous, take the most reasonable option and say what you assumed.

Changes to authentication, permissions, tenant isolation, destructive migrations or security configuration go on a branch with a pull request: do not merge them, a person reviews them.

## Ask first

- Deleting data, volumes or environments; rewriting published history.
- Deploying to production.
- When the task can only be completed by breaking a rule.

## Never

- Weaken, skip or delete tests to make them pass.
- Commit secrets or `.env` files, or write secrets and tokens to logs.
- Disable security controls to make something work.
- Use production credentials or copy production data.

## Database tables

- The primary key of every table is `id_<table name>`, filled by a database sequence. Natural or composite keys become unique constraints.
- Column names are in English. A foreign key references the primary key of the other table and has its name, `id_<table name>`.
- Every table records who inserted and who last modified each row: `created_by` and `updated_by`.
- The identifiers of the API stay in their own columns (`user_id`, `group_id`): write references with `key_of`.
- A field with a finite set of values references a domain table `enum_<domain>` (`code`, `description`, `description_it`, `description_en`, `valid_from`, `valid_to`): use `domain_table` and `domain_field` from `domains.py`, and add values with a migration.

## About this project

The directory of the people and agents of an application, and what each may do (users, agent clients, groups, roles, profiles, menus). See `README.md`.

- The code is in `backend/`; the `make` commands run from the repository root.
- `api/openapi.yaml` is the source of truth for the API: the tests fail if the code diverges from it.
- Feature specifications are in `specs/`.
- Most features here touch permissions or tenant isolation: put those on a branch with a pull request.
- Pushing a `v*` tag publishes the Docker image, so it is a release: push it only once tests and CI pass.
