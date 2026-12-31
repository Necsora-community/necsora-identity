# necsora-identity

Users, roles and agent clients per tenant, linked to an external identity provider

> Status: `experimental` (v0.18). A [Necsora](https://necsora.com) component, generated from [component-template](https://github.com/Necsora-community/component-template).

## Quickstart

```bash
docker compose up --build
curl http://localhost:8080/health
curl -X POST http://localhost:8080/v1/tenants/fit-point/users -H 'Content-Type: application/json' \
  -d '{"email": "ada@example.com", "displayName": "Ada", "externalSubject": "user_2abc"}'
curl 'http://localhost:8080/v1/tenants/fit-point/users?externalSubject=user_2abc'
```

`docker compose` starts the component with Postgres and NATS, with **authentication disabled** (`AUTH_MODE=none`), for local use only. Interactive API docs: http://localhost:8080/docs

Without Docker:

```bash
make install
make dev        # SQLite file, auth disabled, auto-reload
```

## What it does

The directory of the people and agents of an application, and what each may do: **users**, the **agent clients** that act for them, **groups** and **roles**. An agent client has an accountable owner (an active user) and a fixed list of scopes it can never exceed.

Everything lives in an **application tenant**, which the calling application chooses and passes in the path (`/v1/tenants/fit-point/users`). A tenant needs no setup: it exists as soon as something is stored under it. Data is keyed by the customer tenant of the token (`tid`, which the caller cannot choose) **and** the tenant of the path, so the same `fit-point` under two customers is two unrelated tenants. This component does not sign anyone in and does not issue tokens.

- A signed-in person registers themselves with `registerCurrentUser`: identifier, email and name come from their token (`sub`, `email`, `email_verified`, `name`), never from the request. A user already created with that email is linked, not duplicated.
- A new user joins the group `users`, when the tenant has it.
- Emails are lower-cased and unique **within a tenant**, and so are external subjects; the same person can exist in several tenants.
- A **role** is a set of permissions, assigned to users, agents and groups. A **permission** is to run a function, or to see a type of data, that a module declared in the tenant. Someone has the permissions of their own roles and of the roles of their groups valid today; `checkPermission` answers for one, `listSubjectPermissions` says where each comes from. Without a role granting it, a permission is denied. An agent also needs, among its scopes, the one the module declared for the permission. Nothing is cached: a change applies from the next check. This component answers; enforcing the answer is up to whoever runs the function.
- A group can **inherit** from another of the same tenant: if A inherits from B, the members of A are members of B, with its roles and profiles, and not the other way round. Inheritance is transitive, has no cycles and at most 10 levels. It passes only through groups valid today; a group that is not valid still lists who reaches it. A membership says whether it is `direct` and from which groups it comes (`viaGroupIds`); an inherited one is removed where it was added.
- A **profile** is a named set of roles, assigned to users, agents and groups like a role. It is valid from a day to an optional last day (UTC): outside them it grants nothing but keeps its roles and assignments. What a profile holds counts as it is at the time of each check.
- Every module set up in a tenant has two predefined groups there, `admin` and `users`. Members of `admin` have every permission of that module (an agent within its scopes); `users` grants nothing by itself. Members of the `admin` group of `necsora-identity` can also read and manage groups and roles of their tenant without `necsora-identity:admin` in their token, if it is their own token (not an agent acting for them) and its `sub` is their `externalSubject`. Identity creates its two groups when it is installed (`installModule`); on a tenant installed earlier, install it again.
- A **predefined role** is one a module creates. Administrators assign it but cannot change or delete it; withdrawn, it becomes an ordinary role called `<name> (<module>)`.
- The **menu** of a tenant is a tree of items (description, notes, URL, order), at most 10 levels and 1000 items, managed by its administrators. Each item has zero or more roles. `getSubjectMenu` returns what a user or agent sees: the items with one of the roles they hold today (direct, through groups or profiles) and the items above them, which come without their URL and with `accessible: false` unless one of their roles is held too. Seeing an item grants no permission, and agent scopes change nothing here; being in an `admin` group matters only through the roles that group holds. A URL is a path starting with `/` or an `http(s)` address.
- Installing identity in a tenant (`installModule`) creates the **default menu**: `admin`, with `users`, `agents`, `groups`, `roles`, `profiles` and `menu` under it (URLs `/admin/<name>`; the pages are the application's). They carry the predefined role `administrator`, which the `admin` group of `necsora-identity` is given; being in the `admin` group of another module shows nothing. These items (`predefined: true`) cannot be renamed, moved or deleted, nor their URL or role changed; notes and position can, and you can add your own items under them. Installing again restores what is missing, including the role of the group. A tenant installed before 0.13 gets the menu when 0.13 is installed.
- A **group** is a set of users and agents of a tenant. Its name is unique there, ignoring case. It is valid from a day (by default the day it is created) to an optional last day, both UTC: outside them it keeps its members, but is not among their groups. Groups grant no permissions.
- Deactivating a person or revoking an agent removes them from every group.
- A **predefined group** is one a module creates when it is set up in a tenant. Its members are managed like any other; it cannot be renamed, dated or deleted until the module withdraws it, and then it becomes an ordinary group called `<name> (<module>)`.
- Deactivating a person revokes every agent they own in that tenant: nothing keeps acting for someone who is no longer there.
- A deactivated person can be reactivated (`reactivateUser`). They join the group `users` again; other groups, roles, profiles and revoked agents are not restored. There is no deletion of users.
- Every authenticated call is counted per hour, customer tenant, application tenant and operation (table `usage_hourly`); `getUsage` returns the caller's own usage. Every call is also kept in the call log (table `usage_calls`: when, who, which operation and path, status, duration; never the content) for `USAGE_CALL_RETENTION_DAYS` (90 by default) and `listCalls` returns the caller's own, newest first.

## API

The contract is [`api/openapi.yaml`](api/openapi.yaml) and is the source of truth: the test suite fails if the implementation diverges from it. Reading needs `necsora-identity:read`; every change needs `necsora-identity:admin`. The token must carry a customer tenant (`tid`).

| Operation | Method and path | Scope |
|---|---|---|
| `createUser` | `POST /v1/tenants/{tenantId}/users` | admin |
| `registerCurrentUser` | `PUT /v1/tenants/{tenantId}/me` | read, own token with a verified email |
| `listUsers` | `GET /v1/tenants/{tenantId}/users?email=&externalSubject=&status=` | read |
| `getUser` | `GET /v1/tenants/{tenantId}/users/{userId}` | read |
| `updateUser` | `PATCH /v1/tenants/{tenantId}/users/{userId}` | admin |
| `deactivateUser` | `POST /v1/tenants/{tenantId}/users/{userId}/deactivation` | admin |
| `reactivateUser` | `POST /v1/tenants/{tenantId}/users/{userId}/reactivation` | admin |
| `registerAgentClient` | `POST /v1/tenants/{tenantId}/agent-clients` | admin |
| `listAgentClients`, `getAgentClient` | `GET /v1/tenants/{tenantId}/agent-clients[/{agentClientId}]` | read |
| `revokeAgentClient` | `POST /v1/tenants/{tenantId}/agent-clients/{agentClientId}/revocation` | admin |
| `getUsage` | `GET /v1/usage?tenantId=&from=&to=` (account level) | read |
| `listCalls` | `GET /v1/calls?tenantId=&operation=&status=&errorsOnly=&from=&to=&cursor=&limit=` (account level) | read |
| `createGroup` | `POST /v1/tenants/{tenantId}/groups` | admin |
| `listGroups`, `getGroup` | `GET /v1/tenants/{tenantId}/groups[/{groupId}]` (`?name=` on the list) | read |
| `updateGroup`, `deleteGroup` | `PATCH`, `DELETE /v1/tenants/{tenantId}/groups/{groupId}` | admin |
| `addGroupMember`, `removeGroupMember` | `PUT`, `DELETE /v1/tenants/{tenantId}/groups/{groupId}/members/{memberId}` | admin |
| `listGroupMembers` | `GET /v1/tenants/{tenantId}/groups/{groupId}/members` | read |
| `listMemberGroups` | `GET /v1/tenants/{tenantId}/members/{memberId}/groups` | read |
| `addInheritedGroup`, `removeInheritedGroup` | `PUT`, `DELETE /v1/tenants/{tenantId}/groups/{groupId}/inherited-groups/{inheritedGroupId}` | admin |
| `listInheritedGroups`, `listInheritingGroups` | `GET /v1/tenants/{tenantId}/groups/{groupId}/inherited-groups`, `…/inheriting-groups` | read |
| `createRole` | `POST /v1/tenants/{tenantId}/roles` | admin |
| `listRoles`, `getRole` | `GET /v1/tenants/{tenantId}/roles[/{roleId}]` (`?name=&module=` on the list) | read |
| `updateRole`, `deleteRole` | `PATCH`, `DELETE /v1/tenants/{tenantId}/roles/{roleId}` | admin |
| `assignRole`, `unassignRole` | `PUT`, `DELETE /v1/tenants/{tenantId}/roles/{roleId}/assignments/{subjectId}` | admin |
| `listRoleAssignments` | `GET /v1/tenants/{tenantId}/roles/{roleId}/assignments` | read |
| `listDeclaredPermissions` | `GET /v1/tenants/{tenantId}/permissions?module=` | read |
| `checkPermission` | `GET /v1/tenants/{tenantId}/subjects/{subjectId}/permission-check?module=&kind=&name=` | read |
| `listSubjectPermissions` | `GET /v1/tenants/{tenantId}/subjects/{subjectId}/permissions` | read |
| `setUpModulePermissions`, `removeModulePermissions` | `PUT`, `DELETE /v1/tenants/{tenantId}/modules/{module}/permissions` | setup |
| `createProfile` | `POST /v1/tenants/{tenantId}/profiles` | admin |
| `listProfiles`, `getProfile` | `GET /v1/tenants/{tenantId}/profiles[/{profileId}]` (`?name=` on the list) | read |
| `updateProfile`, `deleteProfile` | `PATCH`, `DELETE /v1/tenants/{tenantId}/profiles/{profileId}` | admin |
| `addProfileRole`, `removeProfileRole` | `PUT`, `DELETE /v1/tenants/{tenantId}/profiles/{profileId}/roles/{roleId}` | admin |
| `assignProfile`, `unassignProfile` | `PUT`, `DELETE /v1/tenants/{tenantId}/profiles/{profileId}/assignments/{subjectId}` | admin |
| `listProfileAssignments` | `GET /v1/tenants/{tenantId}/profiles/{profileId}/assignments` | read |
| `createMenuItem` | `POST /v1/tenants/{tenantId}/menu-items` | admin |
| `listMenuItems`, `getMenuItem` | `GET /v1/tenants/{tenantId}/menu-items[/{menuItemId}]` | read |
| `updateMenuItem`, `deleteMenuItem` | `PATCH`, `DELETE /v1/tenants/{tenantId}/menu-items/{menuItemId}` | admin |
| `addMenuItemRole`, `removeMenuItemRole` | `PUT`, `DELETE /v1/tenants/{tenantId}/menu-items/{menuItemId}/roles/{roleId}` | admin |
| `getSubjectMenu` | `GET /v1/tenants/{tenantId}/subjects/{subjectId}/menu` | read |
| `setUpModuleGroups`, `removeModuleGroups` | `PUT`, `DELETE /v1/tenants/{tenantId}/modules/{module}/groups` | setup |

Lists use cursor pagination (`limit`, `cursor`, `nextCursor`). Errors follow Problem Details (RFC 9457).

## Modules

A module of an application that needs identity:

1. declares `requires={"necsora-identity": "^0.18"}` (also `requires.components` in its manifest);
2. in `on_install`, which also runs on upgrade and reinstall, calls `setUpModuleGroups` with the full list of its groups in that tenant, and `setUpModulePermissions` with its functions, types of data (each with the scope an agent needs) and predefined roles; a failure aborts its installation;
3. in `on_uninstall` and `on_purge`, calls `removeModuleGroups` and `removeModulePermissions`.

These calls need the scope `necsora-identity:setup`: give it to module tokens only, never to tenant administrators. The application installs modules in dependency order and uninstalls them in reverse.

## Events

Published as CloudEvents through a transactional outbox (an event exists if and only if the change was committed) and relayed to the broker:

| Type | Data schema |
|---|---|
| `com.necsora.necsora-identity.user.created` | [`events/user.created.json`](events/user.created.json) |
| `com.necsora.necsora-identity.user.deactivated` | [`events/user.deactivated.json`](events/user.deactivated.json) |
| `com.necsora.necsora-identity.user.reactivated` | [`events/user.reactivated.json`](events/user.reactivated.json) |
| `com.necsora.necsora-identity.agent-client.registered` | [`events/agent-client.registered.json`](events/agent-client.registered.json) |
| `com.necsora.necsora-identity.agent-client.revoked` | [`events/agent-client.revoked.json`](events/agent-client.revoked.json) |
| `com.necsora.necsora-identity.group.created` | [`events/group.created.json`](events/group.created.json) |
| `com.necsora.necsora-identity.group.updated` | [`events/group.updated.json`](events/group.updated.json) |
| `com.necsora.necsora-identity.group.deleted` | [`events/group.deleted.json`](events/group.deleted.json) |
| `com.necsora.necsora-identity.group.member-added` | [`events/group.member-added.json`](events/group.member-added.json) |
| `com.necsora.necsora-identity.group.member-removed` | [`events/group.member-removed.json`](events/group.member-removed.json) |
| `com.necsora.necsora-identity.role.created` | [`events/role.created.json`](events/role.created.json) |
| `com.necsora.necsora-identity.role.updated` | [`events/role.updated.json`](events/role.updated.json) |
| `com.necsora.necsora-identity.role.deleted` | [`events/role.deleted.json`](events/role.deleted.json) |
| `com.necsora.necsora-identity.role.assigned` | [`events/role.assigned.json`](events/role.assigned.json) |
| `com.necsora.necsora-identity.role.unassigned` | [`events/role.unassigned.json`](events/role.unassigned.json) |
| `com.necsora.necsora-identity.profile.created` | [`events/profile.created.json`](events/profile.created.json) |
| `com.necsora.necsora-identity.profile.updated` | [`events/profile.updated.json`](events/profile.updated.json) |
| `com.necsora.necsora-identity.profile.deleted` | [`events/profile.deleted.json`](events/profile.deleted.json) |
| `com.necsora.necsora-identity.profile.assigned` | [`events/profile.assigned.json`](events/profile.assigned.json) |
| `com.necsora.necsora-identity.profile.unassigned` | [`events/profile.unassigned.json`](events/profile.unassigned.json) |
| `com.necsora.necsora-identity.group-inheritance.created` | [`events/group-inheritance.created.json`](events/group-inheritance.created.json) |
| `com.necsora.necsora-identity.group-inheritance.deleted` | [`events/group-inheritance.deleted.json`](events/group-inheritance.deleted.json) |
| `com.necsora.necsora-identity.menu-item.created` | [`events/menu-item.created.json`](events/menu-item.created.json) |
| `com.necsora.necsora-identity.menu-item.updated` | [`events/menu-item.updated.json`](events/menu-item.updated.json) |
| `com.necsora.necsora-identity.menu-item.deleted` | [`events/menu-item.deleted.json`](events/menu-item.deleted.json) |

Every event carries `customerid` and `tenantid`. Full description in [`events/asyncapi.yaml`](events/asyncapi.yaml). To consume events from other components, add handlers in `backend/necsora_identity/handlers.py`: each runs at most once per event, in a transaction.

## Use from an agent (MCP)

The component is also an MCP server at `/mcp` (Streamable HTTP). Every API operation is a tool with the same name as its `operationId` (`listUsers`, `registerAgentClient`, …), with the same token, scopes, tenant isolation and errors as the API.

```json
{
  "mcpServers": {
    "necsora-identity": {
      "type": "http",
      "url": "http://localhost:8080/mcp",
      "headers": { "Authorization": "Bearer <token>" }
    }
  }
}
```

## Configuration

| Variable | Required | Description |
|---|---|---|
| `DB_URL` | yes | Postgres URL; the component uses its own schema `necsora_identity` |
| `BUS_URL` | in production | Event broker, e.g. `nats://nats:4222`; unset = in-process only |
| `AUTH_MODE` | no | `oidc` (default) or `none` for local development |
| `OIDC_ISSUER_URL` | with `oidc` | Token issuer |
| `OIDC_AUDIENCE` | with `oidc` | Expected audience |
| `LOG_LEVEL` | no | `debug`, `info` (default), `warn`, `error` |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | no | Enables tracing (install the `otel` extra) |
| `NECSORA_IDENTITY_MIGRATE_ON_START` | no | Apply migrations at startup (default `true`) |
| `NECSORA_IDENTITY_CLERK_SECRET_KEY` | no | Secret key of Clerk; empty = no synchronization. A secret |
| `NECSORA_IDENTITY_CLERK_CUSTOMER` | with the key | Customer tenant (`tid`) whose users are synchronized |
| `NECSORA_IDENTITY_CLERK_SCOPES` | no | Scopes that roles named after them give, space separated |
| `USAGE_CALL_RETENTION_DAYS` | no | How long the call log is kept, in days (default `90`) |

The Docker image carries the built frontend and serves it at `/`, with the API on the same origin
(`make up`, then http://localhost:8080). It is configured when the container starts:

| Variable | Description |
|---|---|
| `NECSORA_IDENTITY_FRONTEND_TENANT` | Application tenant (default `demo`) |
| `NECSORA_IDENTITY_FRONTEND_CLERK_PUBLISHABLE_KEY` | Sign-in with Clerk; empty = no sign-in |
| `NECSORA_IDENTITY_FRONTEND_CLERK_JWT_TEMPLATE` | Only if the claims are in a Clerk JWT template |
| `NECSORA_IDENTITY_FRONTEND_DIR` | Set by the image; empty = the frontend is not served |

It works at the root of a host and behind a gateway under a path, which must end with a slash (`/identity/`).

## Clerk

With `NECSORA_IDENTITY_CLERK_SECRET_KEY` set, the component keeps the accounts of Clerk aligned
with its users: a new user gets an account, a deactivated one is banned (and unbanned when reactivated). A role of the tenant named
after a scope listed in `NECSORA_IDENTITY_CLERK_SCOPES`, assigned to a user directly, gives them
that scope. `necsora-identity:setup` is never given. Whoever can manage roles can give any listed
scope, so list only those.
## Frontend

`frontend/` is a React app (Vite) with the screens of this component: users, agents, groups,
roles, profiles and menu, and the profile photo of the signed-in person.

```bash
make frontend-install
make frontend-dev      # http://localhost:5173, with `make up` or `make dev` running
make frontend-check    # lint, tests and build
```

The Roles screen creates a role for each scope of this component; `VITE_SCOPE_ROLES` adds the
scopes of other components (space separated), for the synchronization with Clerk.


## Development

```bash
make install    # dependencies, including dev tools
make test       # unit, events, MCP and Schemathesis contract tests (no external services)
make lint       # ruff check + format check
make format     # apply formatting
```

New database migration:

```bash
cd backend
DB_URL=postgresql://... alembic revision -m "add something"
```

### Spec-driven development (GitHub Spec Kit)

[Spec Kit](https://github.com/github/spec-kit) is set up for Claude Code (`.specify/`, `.claude/skills/`): `/speckit-specify` → `/speckit-plan` → `/speckit-tasks` → `/speckit-implement`. The principles of the project are in `.specify/memory/constitution.md`.

Optionally, `make spec-init` adds the [TDD extension](https://github.com/d0whc3r/spec-kit-tdd), which makes the implementation phase test-first. It is community-maintained: Spec Kit asks for confirmation before installing it.

## Use in a Necsora application

```yaml
components:
  - name: necsora-identity
    version: ^0.18
```

## Keeping up with the template

```bash
copier update
```

## Secrets

Passwords, keys and tokens are stored in a secret manager, never in the repository or in `.env` files. The component reads plain environment variables: your secret manager injects them at startup.

Create these secrets for local development:

| Secret | Used by | Example |
|---|---|---|
| `DB_URL` | `make dev-secrets` | `sqlite:///./dev.db` or a Postgres URL with its password |
| `AUTH_MODE` | `make dev-secrets` | `none` locally; `oidc` (with `OIDC_ISSUER_URL`, `OIDC_AUDIENCE`) elsewhere |
| `POSTGRES_PASSWORD` | `make up-secrets` | a URL-safe random string |

Set `SECRETS_RUN` to the command of your secret manager that runs a program with those variables (as an argument, or exported in your shell):

```bash
make dev-secrets SECRETS_RUN="<secret-manager run command>"     # without Docker
make up-secrets SECRETS_RUN="<secret-manager run command>"      # with Docker Compose
```

Postgres sets its password only when the volume is first created: after changing `POSTGRES_PASSWORD`, run `docker compose down -v` (this deletes the local data).

In CI and production, give the platform its own credentials for the secret manager, with access only to the secrets of this component.

## License

[GNU AGPL-3.0](LICENSE), with the attribution requirement in [`NOTICE`](NOTICE).
