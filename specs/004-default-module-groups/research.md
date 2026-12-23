# Research: The admin and users groups

## When the groups are created

- **Decision**: `setUpModuleGroups` (002) always ensures `admin` and `users`, whatever its list.
  Identity does the same for itself in its `on_install`.
- **Rationale**: spec clarification; no module has to remember them.
- **Protection**: leaving them out of a list does not withdraw them; only `removeModuleGroups`
  does. The setup operations refuse the module `necsora-identity` (409): identity manages its own.

## Permissions of admin members

- **Decision**: at check time, a subject in the valid predefined `admin` group of module M holds
  every declared permission of M; an agent only those within its scopes.
- **Rationale**: FR-004 includes permissions declared later, so nothing is stored.

## Administering without the token permission

- **Decision**: a route passes if the token has the scope, or if the token is a person's own
  (no `act` claim), its `sub` is the `externalSubject` of an active user of the tenant, and that
  user is in identity's `admin` group.
- **Rationale**: FR-006. An agent's limit is its scopes (003), so membership adds nothing to an
  agent's token, and agent clients have no subject to match anyway.
