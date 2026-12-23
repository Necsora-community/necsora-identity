# API contract: Profiles

All under `/v1/tenants/{tenantId}`; each is also an MCP tool. Reading needs
`necsora-identity:read`, changing `necsora-identity:admin`; members of identity's `admin` group may
do both (004).

| operationId | Method and path | Success |
|---|---|---|
| `createProfile` | `POST /profiles` | 201 |
| `listProfiles` | `GET /profiles?name=` | 200, page, expired ones included |
| `getProfile` | `GET /profiles/{profileId}` | 200 |
| `updateProfile` | `PATCH /profiles/{profileId}` | 200 |
| `deleteProfile` | `DELETE /profiles/{profileId}` | 204 |
| `addProfileRole` | `PUT /profiles/{profileId}/roles/{roleId}` | 200, profile; safe to repeat |
| `removeProfileRole` | `DELETE /profiles/{profileId}/roles/{roleId}` | 204; safe to repeat |
| `assignProfile` | `PUT /profiles/{profileId}/assignments/{subjectId}` | 200; safe to repeat |
| `unassignProfile` | `DELETE /profiles/{profileId}/assignments/{subjectId}` | 204; safe to repeat |
| `listProfileAssignments` | `GET /profiles/{profileId}/assignments` | 200, page |

- Profile: `{ "id", "name", "validFrom", "validTo", "roleIds", "createdAt" }`.
- Update: `name`, `validFrom`, `validTo`; `"validTo": null` removes the end.
- A permission source (003) gains `profileId` (string or `null`) (FR-008).

Errors: 404 profile, role or subject not in the tenant; 409 name used, or assigning to a
deactivated user or revoked agent; 422 invalid input or end before start.
