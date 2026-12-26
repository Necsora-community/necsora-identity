# API changes

No new operation. `api/openapi.yaml` is the source of truth.

- `MenuItemOut` gains the required boolean `predefined`, in `createMenuItem`, `listMenuItems`,
  `getMenuItem`, `updateMenuItem` and `addMenuItemRole`.
- On a predefined item these answer `409`:
  - `updateMenuItem`, when `description`, `url` or `parentId` would change;
  - `deleteMenuItem`;
  - `addMenuItemRole` and `removeMenuItemRole`.
- `createMenuItem` accepts a predefined item as `parentId` (FR-005).
- `getSubjectMenu` is unchanged.
- The role `administrator` appears in `listRoles` with `module: necsora-identity`; it is assigned
  and unassigned like any predefined role.
