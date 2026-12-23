# Research: Roles and permissions

## What a module declares

- **Decision**: per tenant, one idempotent call with its functions, data types and predefined
  roles, separate from its groups (002), with `necsora-identity:setup`.
- **Rationale**: spec clarification; same mechanism as 002.

## Agents and scopes

- **Decision**: every declared function and data type names the scope an agent needs for it. An
  agent has the permission only if a role grants it **and** its scopes include that scope.
- **Rationale**: FR-008 requires the limit, and nothing links a scope such as `billing:write` to a
  function. The spec does not say how: **to be confirmed**.
- **Alternatives considered**: guessing from names; letting agents have no function or data whose
  name is not a scope.

## A withdrawn permission

- **Decision**: it leaves the declarations; roles keep their reference, which grants nothing while
  undeclared.
- **Rationale**: the spec's edge case, and a module installed again restores the tenant's own
  roles.

## Predefined roles

- **Decision**: a role with a `module`. Only that module's setup changes it, and only with its own
  permissions. Withdrawn: `module` emptied, renamed `<name> (<module>)`, assignments kept.
- **Rationale**: FR-014, as for predefined groups.

## Resolution

- **Decision**: computed on each check: active subject, its assignments and those of its valid
  groups, their declared permissions, then the scope filter for agents.
- **Rationale**: FR-010 with nothing to invalidate.

## Deactivation and group deletion

- **Decision**: delete the assignments of a deactivated user, a revoked agent and a deleted group,
  publishing `role.unassigned` for each.
- **Rationale**: none of the three can return; FR-011.
