# Event contract: Group inheritance

CloudEvents through the outbox, with `customerid` and `tenantid`.

| Type | When | `subject` |
|---|---|---|
| `com.necsora.necsora-identity.group-inheritance.created` | a relation is created (not on a repeated request) | inheriting group id |
| `com.necsora.necsora-identity.group-inheritance.deleted` | a relation is deleted, or dropped with its group | inheriting group id |

Data of both: `{ "groupId": "<26 chars>", "inheritedGroupId": "<26 chars>" }`, both required.

No event per inherited member: consumers read the lists again.
