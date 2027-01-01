# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.18.3] - 2027-01-01

### Changed
- With `NECSORA_IDENTITY_FRONTEND_ADMIN_ONLY`, the settings open from the photo and there is no settings button

## [0.18.2] - 2027-01-01

### Added
- `NECSORA_IDENTITY_FRONTEND_ADMIN_ONLY`: the top bar has only Admin, notifications, settings and photo

## [0.18.1] - 2027-01-01

### Added
- `#/admin/<screen>` in the address opens that administration screen, for links from other applications

### Removed
- The `report-deployment` workflow: the Necsora catalog is retired

## [0.18.0] - 2026-12-30

### Added
- The manifest declares the frontend (`provides.ui`), and the frontend links the other components deployed with it

### Changed
- The first sign-in in a tenant also creates the default menu, so no installation is needed

## [0.17.1] - 2026-12-30

### Fixed
- The frontend also works under a gateway path, such as `/identity/`

## [0.17.0] - 2026-12-30

### Added
- The Docker image serves the frontend at `/`, configured at run time (`NECSORA_IDENTITY_FRONTEND_*`)

## [0.16.0] - 2026-12-29

### Added
- Optional synchronization with Clerk: accounts for new users, bans for deactivated ones, and scopes from roles named after them (`NECSORA_IDENTITY_CLERK_*`). It replaces the `clerk-sync` component
- `role.deleted` events list the users who held the role (`userIds`)
- Profile photo of the signed-in person: `GET`, `PUT` and `DELETE /v1/me/avatar`
- A frontend (`frontend/`) with the screens of the component: users, agents, groups, roles, profiles and menu

### Upgrading
An application that ran `clerk-sync` removes it and sets `NECSORA_IDENTITY_CLERK_SECRET_KEY`, `..._CUSTOMER` and `..._SCOPES`. Running both would call Clerk twice.

## [0.15.2] - 2026-12-27

### Fixed
- When the identity provider cannot be reached, requests are refused with 503 instead of 500 or 401 (necsora-core 0.8.1)

## [0.15.1] - 2026-12-27

### Fixed
- The Docker image contains `LICENSE` and `NOTICE`, in `/licenses/`

## [0.15.0] - 2026-12-27

### Changed
- **Breaking (database):** the fields with a finite set of values (user and agent client status, member and subject type, permission kind) reference domain tables `enum_<domain>`, with code, descriptions (also Italian and English) and validity dates. The API does not change

### Upgrading
Back up the database and stop the component: migration `0015` runs at startup and keeps the values. It stops if a row holds a value that is not in its domain. `alembic downgrade 0014` goes back.

## [0.14.0] - 2026-12-27

### Added
- `AGENTS.md` and `CLAUDE.md`: instructions for agents, following the Necsora development standards

### Changed
- **Breaking (database):** every table has the primary key `id_<table>` from a sequence, `created_by` and `updated_by`. Foreign keys reference that key and have its name. The identifiers of the API and of the events are unchanged, now in columns such as `user_id` and `group_id`
- Requires necsora-core 0.8.0

### Upgrading
Back up the database and stop the component: migration `0014` rebuilds every table and keeps its rows, and it runs at startup. `alembic downgrade 0013` goes back. Rows written before have `system:migration` as author.

## [0.13.0] - 2026-12-26

### Added
- Default menu (migration `0013`): installing identity in a tenant creates `admin` and an item for each administration area, seen through the predefined role `administrator`, given to identity's `admin` group. A tenant installed earlier gets it when 0.13 is installed
- Menu items have `predefined`; on those, changing description, URL, parent or roles and deleting are refused

### Changed
- Members of identity's `admin` group now see the default menu

## [0.12.0] - 2026-12-24

### Added
- Menus (migration `0012`): a tree of items per tenant, each seen by the holders of its roles: `createMenuItem`, `listMenuItems`, `getMenuItem`, `updateMenuItem`, `deleteMenuItem`, `addMenuItemRole`, `removeMenuItemRole`, `getSubjectMenu`
- Events `menu-item.created`, `menu-item.updated`, `menu-item.deleted`

### Changed
- Deleting a role also takes it away from every menu item; purging a tenant also deletes its menu

## [0.11.0] - 2026-12-24

### Added
- `registerCurrentUser` (`PUT /v1/tenants/{tenantId}/me`): the signed-in person becomes a user, or is linked to the one with their verified email

### Changed
- A new user joins the group `users`, when the tenant has it

## [0.10.0] - 2026-12-24

### Added
- Group inheritance (migration `0011`): `addInheritedGroup`, `removeInheritedGroup`, `listInheritedGroups`, `listInheritingGroups`; no cycles, at most 10 levels
- Events `group-inheritance.created` and `group-inheritance.deleted`
- Members of a group and groups of a member have `direct` and `viaGroupIds`; inherited members get the roles, profiles and `admin` rights of the group

### Changed
- `removeGroupMember` answers 409 for a member who is only inherited

## [0.9.0] - 2026-12-24

### Added
- Profiles (migration `0010`): sets of roles with a validity start date and an optional end date, assigned to users, agents and groups
- Events `profile.created`, `profile.updated`, `profile.deleted`, `profile.assigned`, `profile.unassigned`
- A permission source has `profileId`

### Changed
- Deleting a role takes it out of every profile; deactivating a user, revoking an agent and deleting a group also drop their profile assignments

## [0.8.0] - 2026-12-24

### Added
- Every module set up in a tenant has the predefined groups `admin` and `users`; `installModule` creates identity's own. **Tenants installed earlier must run `installModule` again.**
- Members of a module's `admin` group have all its permissions (source `admin-group`)
- Members of identity's `admin` group can read and manage groups and roles of their tenant without the token scope

### Changed
- `setUpModuleGroups` and `setUpModulePermissions`, and their removals, refuse the module `necsora-identity` (409)

## [0.7.0] - 2026-12-24

### Breaking
- The fixed user roles (`owner`, `admin`, `member`, `viewer`) are removed (migration `0009`): `role` leaves the user bodies, the `listUsers` filter and `user.created`, and a tenant no longer has to keep an active owner. Existing values are **dropped, not converted**, and cannot be recovered. A client that still sends `role` is ignored.

### Added
- Roles and permissions (migration `0008`): roles and their assignments to users, agents and groups, the permissions modules declare, `checkPermission` and `listSubjectPermissions`
- Events `role.created`, `role.updated`, `role.deleted`, `role.assigned`, `role.unassigned`

## [0.6.0] - 2026-12-24

### Added
- Predefined groups of modules (migration `0007`): `setUpModuleGroups` and `removeModuleGroups`, with the new scope `necsora-identity:setup`
- Groups and the events `group.created` and `group.updated` have `module`; groups also have `predefined`

### Changed
- `updateGroup` and `deleteGroup` answer 409 on a predefined group
- A group name can be shared by groups of different modules, so `listGroups?name=` may return several

## [0.5.0] - 2026-12-23

### Added
- Groups of users and agents per tenant, with a validity start date and an optional end date (migration `0006`): `createGroup`, `listGroups`, `getGroup`, `updateGroup`, `deleteGroup`, `addGroupMember`, `removeGroupMember`, `listGroupMembers`, `listMemberGroups`
- Events `group.created`, `group.updated`, `group.deleted`, `group.member-added`, `group.member-removed`

### Changed
- Deactivating a user and revoking an agent also remove them from every group
- Purging a tenant also deletes its groups

Groups grant no permissions: existing applications need no change.

## [0.4.0] - 2026-12-23

### Added
- Install and uninstall per application tenant: `GET`/`PUT`/`DELETE /v1/tenants/{tenantId}/installation` (changes need `necsora-identity:admin`). Uninstalling closes the tenant and keeps its data; `purge=true` deletes its users and agent clients. Tenants that never installed the module keep working (migration `0005`)

### Changed
- Uses `necsora-core` 0.7.0

## [0.3.0] - 2026-12-20

### Added
- Call log: every call to a `/v1` operation is kept in the new table `usage_calls` (migration `0004`): time, customer tenant, application tenant, user, agent token, operation, path, status, duration. Never the content. `listCalls` (`GET /v1/calls`) returns the caller's own calls, newest first, with filters and cursor paging. Rows are deleted after `USAGE_CALL_RETENTION_DAYS` (90 by default)

### Changed
- Uses `necsora-core` 0.6.0

## [0.2.1] - 2026-12-20

### Changed
- Uses `necsora-core` 0.4.1, which sends a `User-Agent` when fetching the issuer's keys, so identity works behind Cloudflare without `OIDC_JWKS_URL`.

## [0.2.0] - 2026-12-20

Identity becomes multi-tenant, following `necsora-conventions` 0.5.0: every operation lives under `/v1/tenants/{tenantId}`, with the customer tenant taken from the token (`tid`).

### Changed
- **Breaking:** all paths are now `/v1/tenants/{tenantId}/...`; data is keyed by (customer tenant, application tenant) and a tenant needs no setup
- **Breaking:** organizations and memberships are gone. A user belongs to one tenant and has a role there (`role` on the user); emails and external subjects are unique within a tenant
- **Breaking:** the `organization.created` event and the `organizationId` field of the agent events are removed; events carry `customerid` and `tenantid`
- Uses `necsora-core` 0.4.0; the email pattern no longer relies on `\s`

### Added
- Hourly usage per customer tenant, application tenant and operation (`usage_hourly`), and `getUsage` (`GET /v1/usage`) with the caller's own usage

### Upgrade
- Migration 0003 drops the 0.1.0 tables: 0.1.0 only ran in a test environment, so nothing is carried over

## [0.1.0] - 2026-12-20

### Added
- Organizations, users, memberships with roles (`owner`, `admin`, `member`, `viewer`) and agent clients with an accountable owner and a fixed list of scopes
- Lookup of a person by identity-provider subject (`listUsers?externalSubject=`)
- Deactivating a user, or removing them from an organization, revokes the agents they own
- Events: `organization.created`, `user.created`, `user.deactivated`, `agent-client.registered`, `agent-client.revoked`
- MCP tools for every operation
