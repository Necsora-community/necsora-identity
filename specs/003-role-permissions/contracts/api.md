# API contract: Roles and permissions

All under `/v1/tenants/{tenantId}`; each is also an MCP tool. Reading needs
`necsora-identity:read`, changing `necsora-identity:admin`, module setup `necsora-identity:setup`.

| operationId | Method and path | Success |
|---|---|---|
| `createRole` | `POST /roles` | 201 |
| `listRoles` | `GET /roles?name=&module=` | 200, page |
| `getRole` | `GET /roles/{roleId}` | 200 |
| `updateRole` | `PATCH /roles/{roleId}` | 200 |
| `deleteRole` | `DELETE /roles/{roleId}` | 204 |
| `assignRole` | `PUT /roles/{roleId}/assignments/{subjectId}` | 200; safe to repeat |
| `unassignRole` | `DELETE /roles/{roleId}/assignments/{subjectId}` | 204; safe to repeat |
| `listRoleAssignments` | `GET /roles/{roleId}/assignments` | 200, page |
| `listDeclaredPermissions` | `GET /permissions?module=` | 200, page |
| `checkPermission` | `GET /subjects/{subjectId}/permission-check?module=&kind=&name=` | 200, `{ "allowed": false }` |
| `listSubjectPermissions` | `GET /subjects/{subjectId}/permissions` | 200, page with sources |
| `setUpModulePermissions` | `PUT /modules/{module}/permissions` | 200; safe to repeat |
| `removeModulePermissions` | `DELETE /modules/{module}/permissions` | 204; safe to repeat |

- Role: `{ "id", "name", "module", "predefined", "permissions": [{ "module", "kind", "name" }] }`.
- Setup body: `{ "functions": [{ "name", "scope" }], "data": [{ "name", "scope" }],
  "roles": [{ "name", "permissions": [{ "kind", "name" }] }] }`, the full lists.
- A source: `{ "roleId", "via": "direct" | "group", "groupId" }`.
- A subject is a user, agent or group for assignments; a user or agent for checks.
- A deactivated user or revoked agent: check says `false`; assigning is 409.
- An undeclared permission in a check is `false`, not an error.

Errors: 404 role or subject not in the tenant; 409 name used, or changing a predefined role;
422 invalid input or undeclared permission in a role.

## Changes to users

`role` is removed from create, update, output and the `listUsers` filter. `deactivateUser` no
longer refuses the last owner.
