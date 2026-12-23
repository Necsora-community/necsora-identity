# Research: Groups of users and agents

## One membership table for users and agents

- **Decision**: `group_members` holds `member_id` and `member_type`.
- **Rationale**: one list, one pagination, one row per member (FR-001, FR-005).
- **Alternatives considered**: two tables (two queries to merge on every list and every check).

## Group names

- **Decision**: 1 to 100 characters, unique in the tenant ignoring case, enforced by a unique
  constraint on a case-folded copy. The spec says only "unique".
- **Rationale**: `Sales` and `sales` side by side would be a mistake waiting to happen; emails are
  already lower-cased.
- **Note**: spec 002 allows a predefined group to share a name with a tenant group, so its plan must
  widen this constraint with the module.

## Validity

- **Decision**: `valid_from` and `valid_to` are UTC calendar days, both included. Validity is
  computed when read, never stored.
- **Rationale**: spec assumption; expiry needs no job and sends no notification.

## Deactivation and revocation

- **Decision**: they remove the memberships in the same transaction, publishing one
  `group.member-removed` each. Adding a member locks the user or agent row (`FOR UPDATE`), and so
  do deactivation and revocation.
- **Rationale**: SC-003 must hold when the two requests arrive together.

## Deleting a group

- **Decision**: memberships go with it; only `group.deleted` is published.
- **Rationale**: the group event already says that nobody is in it; FR-009 does not ask for more.
  10,000 events for one request would add nothing.

## Repeated requests

- **Decision**: adding and removing a member are `PUT` and `DELETE`, safe to repeat, with an event
  only when something changes. A unique violation from two concurrent requests is answered as the
  existing state (membership) or 409 (name).
- **Rationale**: US1 scenario 4.
