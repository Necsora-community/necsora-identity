# API contract: Menus by role

All paths are under `/v1/tenants/{tenantId}`. Each operation is also an MCP tool named after its
`operationId`. These go into `api/openapi.yaml` during implementation.

Reading needs `necsora-identity:read`, changing needs `necsora-identity:admin`; members of the
`admin` group of `necsora-identity` can do both in their tenant.

| operationId | Method and path | Success |
|---|---|---|
| `createMenuItem` | `POST /menu-items` | 201, the item |
| `listMenuItems` | `GET /menu-items` | 200, the whole tree with notes and roles |
| `getMenuItem` | `GET /menu-items/{menuItemId}` | 200, the item |
| `updateMenuItem` | `PATCH /menu-items/{menuItemId}` | 200, the item |
| `deleteMenuItem` | `DELETE /menu-items/{menuItemId}` | 204 |
| `addMenuItemRole` | `PUT /menu-items/{menuItemId}/roles/{roleId}` | 200, the item; safe to repeat |
| `removeMenuItemRole` | `DELETE /menu-items/{menuItemId}/roles/{roleId}` | 204; safe to repeat |
| `getSubjectMenu` | `GET /subjects/{subjectId}/menu` | 200, the menu of a user or agent |

Item: `{ "id", "parentId", "description", "notes", "url", "position", "roleIds" }`.

- Create: `description` required; `parentId`, `notes`, `url`, `position` optional.
- Update: only the fields sent change. `parentId`, `notes` and `url` can be set to null
  (`parentId: null` moves to the top level); `description` and `position` cannot.
- `listMenuItems`: `{ "items": [item] }`, depth first, not paginated.
- `getSubjectMenu`: `{ "items": [{ "id", "parentId", "description", "url", "position",
  "accessible" }] }`, depth first, not paginated. A deactivated user or revoked agent gets an
  empty list.

Errors (Problem Details):

- 404: item, role, parent or subject not in this tenant (a group is not a subject).
- 409: item under itself or a descendant; more than 10 levels; deleting an item with children;
  more than 1000 items.
- 422: blank or too long field, URL not accepted.
