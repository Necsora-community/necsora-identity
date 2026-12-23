# API contract: Predefined module groups

## Setup operations (new)

Under `/v1/tenants/{tenantId}`, scope `necsora-identity:setup`. Also MCP tools. Refused (409) when
identity is uninstalled in the tenant.

| operationId | Method and path | Success |
|---|---|---|
| `setUpModuleGroups` | `PUT /modules/{module}/groups` | 200, the module's groups; safe to repeat |
| `removeModuleGroups` | `DELETE /modules/{module}/groups` | 204; safe to repeat |

- Body of `setUpModuleGroups`: `{ "groups": ["..."] }`, the full list, possibly empty. A name left
  out is withdrawn. Names that differ only in case are 422.
- 403 without the scope; 422 invalid module or group name.

## Changes to group operations (001)

- Group gains `module` (string or `null`) and `predefined` (boolean).
- `updateGroup` and `deleteGroup` on a predefined group: 409, `detail` names the module.
- `listGroups?name=` may return several groups with one name.
