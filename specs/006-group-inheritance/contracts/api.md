# API contract: Group inheritance

All paths are under `/v1/tenants/{tenantId}`. Each operation is also an MCP tool named after its
`operationId`. These go into `api/openapi.yaml` during implementation.

Reading needs `necsora-identity:read`, changing needs `necsora-identity:admin`. From 004, members of
the `admin` group of `necsora-identity` can do both in their tenant.

## New operations

| operationId | Method and path | Success |
|---|---|---|
| `addInheritedGroup` | `PUT /groups/{groupId}/inherited-groups/{inheritedGroupId}` | 200, the relation; safe to repeat |
| `removeInheritedGroup` | `DELETE /groups/{groupId}/inherited-groups/{inheritedGroupId}` | 204; safe to repeat |
| `listInheritedGroups` | `GET /groups/{groupId}/inherited-groups` | 200, direct relations from the group |
| `listInheritingGroups` | `GET /groups/{groupId}/inheriting-groups` | 200, direct relations to the group |

Relation: `{ "groupId", "inheritedGroupId", "createdAt" }`. Lists use `limit`, `cursor`,
`nextCursor`.

Errors (Problem Details):

- 404: a group does not exist in this tenant (other tenants included).
- 409: self relation, cycle, or chain longer than 10 levels; `detail` says which.

## Changes to operations of 001 (paths assumed)

- Members of a group, and groups of a member: each item gains `direct` (boolean) and `viaGroupIds`
  (array of group ids). Pagination counts a member or a group once.
- Removing a member who is only inherited: 409, `detail` names the groups of origin (FR-008).
- Removing a member who is direct and inherited: succeeds; they stay a member by inheritance.
- Adding a member who is already inherited: records the direct membership.
