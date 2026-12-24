# Event contract: Menus by role

CloudEvents through the outbox, with `customerid` and `tenantid`; `subject` is the item id.

| Type | When |
|---|---|
| `com.necsora.necsora-identity.menu-item.created` | an item is created |
| `com.necsora.necsora-identity.menu-item.updated` | its fields, parent or roles change (not on a request that changes nothing) |
| `com.necsora.necsora-identity.menu-item.deleted` | an item is deleted |

`created` and `updated` carry `{ "menuItemId", "parentId", "description", "url", "position",
"roleIds" }`; `deleted` carries `{ "menuItemId" }`. Notes are not published. Purging a tenant
publishes nothing.
