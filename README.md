# necsora-identity

Organizations, users, roles and agent clients of a Necsora installation, linked to an external identity provider

> Status: `experimental` (v0.1). A [Necsora](https://necsora.com) component, generated from [component-template](https://github.com/Necsora-community/component-template).

## Quickstart

```bash
docker compose up --build
curl http://localhost:8080/health
curl -X POST http://localhost:8080/v1/organizations -H 'Content-Type: application/json' \
  -d '{"slug": "acme", "name": "Acme"}'
curl -X POST http://localhost:8080/v1/users -H 'Content-Type: application/json' \
  -d '{"email": "ada@example.com", "displayName": "Ada", "externalSubject": "user_2abc"}'
curl 'http://localhost:8080/v1/users?externalSubject=user_2abc'
```

`docker compose` starts the component with Postgres and NATS, with **authentication disabled** (`AUTH_MODE=none`), for local use only. Interactive API docs: http://localhost:8080/docs

Without Docker:

```bash
make install
make dev        # SQLite file, auth disabled, auto-reload
```

## What it does

The directory of a Necsora installation: **organizations**, **users**, the **role** of each user in each organization (`owner`, `admin`, `member`, `viewer`) and the **agent clients** that act for them. An agent client belongs to an organization, has an accountable owner (an active member) and a fixed list of scopes it can never exceed.

It does **not** sign anyone in or issue tokens: that is the job of an external identity provider (for example Clerk). Each user stores the provider's `sub` as `externalSubject`, so any component can turn a token into a person with `listUsers?externalSubject=...`.

Rules the component enforces:

- Email addresses are lower-cased and unique; so are organization slugs and external subjects.
- An organization always keeps at least one owner.
- Only active users of an active organization can become members.
- Deactivating a person revokes every agent they own; removing them from an organization revokes their agents there. Nothing keeps acting for someone who is no longer there.

## API

The contract is [`api/openapi.yaml`](api/openapi.yaml) and is the source of truth: the test suite fails if the implementation diverges from it. Reading needs `necsora-identity:read`; every change needs `necsora-identity:admin`.

| Operation | Method and path | Scope |
|---|---|---|
| `createOrganization` | `POST /v1/organizations` | admin |
| `listOrganizations`, `getOrganization` | `GET /v1/organizations[/{organizationId}]` | read |
| `createUser` | `POST /v1/users` | admin |
| `listUsers` | `GET /v1/users?email=&externalSubject=&organizationId=` | read |
| `getUser` | `GET /v1/users/{userId}` | read |
| `updateUser` | `PATCH /v1/users/{userId}` | admin |
| `deactivateUser` | `POST /v1/users/{userId}/deactivation` | admin |
| `listMembers` | `GET /v1/organizations/{organizationId}/members` | read |
| `setMemberRole` | `PUT /v1/organizations/{organizationId}/members/{userId}` | admin |
| `removeMember` | `DELETE /v1/organizations/{organizationId}/members/{userId}` | admin |
| `registerAgentClient` | `POST /v1/agent-clients` | admin |
| `listAgentClients`, `getAgentClient` | `GET /v1/agent-clients[/{agentClientId}]` | read |
| `revokeAgentClient` | `POST /v1/agent-clients/{agentClientId}/revocation` | admin |

Lists use cursor pagination (`limit`, `cursor`, `nextCursor`). Errors follow Problem Details (RFC 9457). The component is **single-tenant**: organizations are data, not tenants of the installation.

## Events

Published as CloudEvents through a transactional outbox (an event exists if and only if the change was committed) and relayed to the broker:

| Type | Data schema |
|---|---|
| `com.necsora.necsora-identity.organization.created` | [`events/organization.created.json`](events/organization.created.json) |
| `com.necsora.necsora-identity.user.created` | [`events/user.created.json`](events/user.created.json) |
| `com.necsora.necsora-identity.user.deactivated` | [`events/user.deactivated.json`](events/user.deactivated.json) |
| `com.necsora.necsora-identity.agent-client.registered` | [`events/agent-client.registered.json`](events/agent-client.registered.json) |
| `com.necsora.necsora-identity.agent-client.revoked` | [`events/agent-client.revoked.json`](events/agent-client.revoked.json) |

Full description in [`events/asyncapi.yaml`](events/asyncapi.yaml). To consume events from other components, add handlers in `backend/necsora_identity/handlers.py`: each runs at most once per event, in a transaction.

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

### Spec-driven development (GitHub Spec Kit + TDD)

```bash
make spec-init            # AI=claude by default; e.g. make spec-init AI=copilot
```

It installs [Spec Kit](https://github.com/github/spec-kit) and the [TDD extension](https://github.com/d0whc3r/spec-kit-tdd), which makes the implementation phase test-first: `/speckit.specify` → `/speckit.plan` → `/speckit.tasks` → `/speckit.tdd.plan` → `/speckit.tdd.run`. The extension is community-maintained: Spec Kit asks for confirmation before installing it.

## Use in a Necsora application

```yaml
components:
  - name: necsora-identity
    version: ^0.1
```

## Keeping up with the template

```bash
copier update
```

## License

[GNU AGPL-3.0](LICENSE), with the attribution requirement in [`NOTICE`](NOTICE).
