# Research: Group inheritance

## Inherited memberships are computed on read

- **Decision**: store only the relations. Load the tenant's relations and group validity, walk the
  graph in the application, then query direct memberships with `group_id IN (...)`.
- **Rationale**: FR-005 holds by construction. Validity starts and ends by date, with no event
  (spec assumption), so stored copies would go stale on their own.
- **Alternatives considered**: a table of inherited memberships (needs recomputation on every
  change and a daily job); a recursive SQL query (works on both databases, but puts the validity
  rules of FR-009 in SQL, harder to test). Revisit if the performance goals are not met.

## Which groups contribute on a date

- **Decision**: members of group G: walk from G towards the groups that inherit from it, taking and
  expanding only groups valid on the date; G itself is always taken. Groups of a member: start from
  the valid groups they are directly in and walk towards the inherited groups, taking and expanding
  only valid ones.
- **Rationale**: this is FR-009 and 001 FR-016: an invalid group lists its members but counts for
  nobody and passes nothing on.

## Origin of a membership

- **Decision**: the origin is the group or groups where the direct addition was made, not the
  previous step of the chain.
- **Rationale**: US2 needs to know where to act to remove someone.

## Cycles and depth

- **Decision**: before adding "A inherits from B", reject if A = B, if B already reaches A, or if
  (longest chain ending at A) + 1 + (longest chain starting at B) exceeds 10. Validity dates are
  ignored here.
- **Rationale**: an expired group can become valid again, so the stored graph must always be legal.

## Concurrent changes

- **Decision**: on PostgreSQL, take `pg_advisory_xact_lock` on the pair customer and tenant before
  checking and inserting a relation. SQLite (tests, local development) gets no extra lock.
- **Rationale**: two requests could each pass the check and together create a cycle or a chain that
  is too long. A unique constraint cannot express either rule.

## Notifications

- **Decision**: `group-inheritance.created` and `group-inheritance.deleted`, one per relation,
  including relations dropped because a group is deleted. Nothing per inherited member. Purging a
  tenant publishes nothing, as today.
- **Rationale**: FR-010.
