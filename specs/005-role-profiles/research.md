# Research: Profiles

## Resolution

- **Decision**: at check time, the roles of a subject are those assigned to it or its valid groups,
  plus the roles of valid profiles assigned to the same. Then permissions as in 003.
- **Rationale**: FR-005, FR-013, SC-002: nothing stored, nothing to invalidate. A permission
  reached twice counts once.

## Validity

- **Decision**: as for groups: UTC days, both included, computed when read.
- **Rationale**: spec assumption; no expiry job or event.

## Names

- **Decision**: 1 to 100 characters, unique in the tenant ignoring case.
- **Rationale**: as groups and roles. The spec says only "unique" (FR-002).

## Roles inside a profile

- **Decision**: any role of the tenant, predefined ones too. A deleted role leaves every profile; a
  role made ordinary by a module's removal stays.
- **Rationale**: FR-001 and the spec's edge cases.

## Assignments of subjects that go

- **Decision**: deleted with a deactivated user, revoked agent or deleted group, with
  `profile.unassigned` for each, as 003 does for roles.
