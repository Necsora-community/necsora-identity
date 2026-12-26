# Events

No new type or schema. A setup publishes, only for what it actually changes:

| Change | Event |
|---|---|
| administrator role created | `role.created` |
| role given to the `admin` group | `role.assigned` |
| default item created, already with its role | `menu-item.created` |
| default item or its role restored | `menu-item.updated` |

Setting up again with nothing missing publishes none of these.
