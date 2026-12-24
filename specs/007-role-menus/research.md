# Research: Menus by role

## The menu is computed on every request

- **Decision**: load the tenant's items and item roles, take the roles the subject holds
  (`permissions.role_sources` with the groups from `inheritance.valid_groups_of`), keep the
  matching items and their ancestors.
- **Rationale**: FR-008 and FR-011 hold by construction, with the same rules as permission checks.
- **Alternatives considered**: stored menus per subject (stale when validity dates pass).

## Holding a role

- **Decision**: only roles actually given, directly, through a group or a profile. Being in a
  module's `admin` group gives no role, so it adds no item. Agent scopes are ignored.
- **Rationale**: spec assumptions.

## The tree is a flat list

- **Decision**: return every item in one response, depth first, each with `parentId`. No pagination.
- **Rationale**: SC-001 asks for one request. A flat ordered list carries the tree without a
  recursive schema, which MCP clients and contract fuzzing handle badly.
- **Alternatives considered**: nested `children`; cursor pagination as in other lists (a page could
  cut a branch).

## Limit of 1000 items per tenant

- **Decision**: creating item 1001 is rejected.
- **Rationale**: an unpaginated response needs a bound. Twice the size of SC-004.

## Order among siblings

- **Decision**: an integer `position` set by the administrator; by default one more than the highest
  among the siblings. Ties are ordered by id. Positions are never renumbered.
- **Rationale**: FR-004 with a single write per change.

## Tree rules under concurrency

- **Decision**: create, move and delete take the tenant lock already used for group inheritance
  (`lock_tenant`) before checking.
- **Rationale**: two concurrent moves could each pass and together create a cycle.

## Accepted URLs

- **Decision**: up to 2000 characters, either a path starting with a single `/` or an `http://` or
  `https://` address. No whitespace or control characters.
- **Rationale**: the calling application will turn it into a link; `javascript:` and `data:` URLs
  would run code in its users' browsers.

## Role deletion

- **Decision**: `permissions.delete_role` also removes the role from the menu items and publishes
  `menu-item.updated` for each. A withdrawn predefined role keeps its items.
- **Rationale**: spec edge case; same behaviour as profiles.
