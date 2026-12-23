# Event contract: Groups

CloudEvents through the outbox, with `customerid` and `tenantid`; `subject` is the group id. Types
are prefixed `com.necsora.necsora-identity.`.

| Type | When | Data |
|---|---|---|
| `group.created` | a group is created | `groupId`, `name`, `validFrom`, `validTo` |
| `group.updated` | name or dates actually change | the same |
| `group.deleted` | a group is deleted | `groupId` |
| `group.member-added` | a member is added | `groupId`, `memberId`, `memberType` |
| `group.member-removed` | removed by request, deactivation or revocation | `groupId`, `memberId`, `memberType` |

`validTo` is `null` when the group does not expire. All listed fields are required.
