# Event contract: Roles

Prefixed `com.necsora.necsora-identity.`, with `customerid` and `tenantid`; `subject` is the role id.

| Type | When | Data |
|---|---|---|
| `role.created`, `role.updated` | a role is created, or changes | `roleId`, `name`, `module`, `permissions` |
| `role.deleted` | a role is deleted | `roleId` |
| `role.assigned`, `role.unassigned` | an assignment appears or goes | `roleId`, `subjectId`, `subjectType` |

No event when a role is deleted for each of its assignments, and none for declarations.

**Changed**: `user.created` no longer carries `role`.
