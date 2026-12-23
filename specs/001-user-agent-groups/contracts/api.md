# API contract: Groups

All paths are under `/v1/tenants/{tenantId}`. Each operation is also an MCP tool named after its
`operationId`. These go into `api/openapi.yaml` during implementation.

Reading needs `necsora-identity:read`, changing needs `necsora-identity:admin` (specs 003 and 004
add other administrators later).

| operationId | Method and path | Success |
|---|---|---|
| `createGroup` | `POST /groups` | 201, group |
| `listGroups` | `GET /groups?name=` | 200, page of groups, expired ones included |
| `getGroup` | `GET /groups/{groupId}` | 200, group |
| `updateGroup` | `PATCH /groups/{groupId}` | 200, group |
| `deleteGroup` | `DELETE /groups/{groupId}` | 204 |
| `addGroupMember` | `PUT /groups/{groupId}/members/{memberId}` | 200, membership; safe to repeat |
| `removeGroupMember` | `DELETE /groups/{groupId}/members/{memberId}` | 204; safe to repeat |
| `listGroupMembers` | `GET /groups/{groupId}/members` | 200, page of memberships |
| `listMemberGroups` | `GET /members/{memberId}/groups` | 200, page of valid groups |

- Group: `{ "id", "name", "validFrom", "validTo", "createdAt" }`.
- Create: `name`; optional `validFrom`, `validTo`. Update: any of the three; `"validTo": null`
  removes the end date.
- Membership: `{ "groupId", "memberId", "memberType", "addedAt" }`.
- Lists use `limit`, `cursor`, `nextCursor`.

Errors (Problem Details):

- 404: group or member not in this tenant.
- 409: name already used; adding a deactivated user or revoked agent; module uninstalled.
- 422: invalid input, including an end date before the start.
