# API contract: admin and users groups

No new operation.

- `setUpModuleGroups`: the answer always includes `admin` and `users`. Module `necsora-identity`:
  409, also for `removeModuleGroups`.
- Operations on groups and roles (and later profiles and inheritance): also open to members of
  identity's `admin` group, reading and changing, in their tenant only. Otherwise 403 as today.
- Module setup, users, agent clients and installation: unchanged.
- A permission source (003) gains `"via": "admin-group"`, with `groupId` and no `roleId`.
- Identity's own groups are created by `installModule`; run it again on tenants installed earlier.
