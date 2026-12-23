# Event contract: Profiles

Prefixed `com.necsora.necsora-identity.`, with `customerid` and `tenantid`; `subject` is the
profile id.

| Type | When | Data |
|---|---|---|
| `profile.created`, `profile.updated` | created; name, dates or roles change | `profileId`, `name`, `validFrom`, `validTo`, `roleIds` |
| `profile.deleted` | deleted | `profileId` |
| `profile.assigned`, `profile.unassigned` | an assignment appears or goes | `profileId`, `subjectId`, `subjectType` |

Deleting a role publishes `profile.updated` for each profile that held it. Expiry publishes
nothing.
