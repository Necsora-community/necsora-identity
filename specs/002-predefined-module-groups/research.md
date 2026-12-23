# Research: Predefined module groups

## How a module declares its groups

- **Decision**: in its setup, per tenant, as decided by the user on 2026-12-23: the module's
  `on_install` sends identity the full list of groups it needs in that tenant.
- **Rationale**: the application already installs modules in dependency order, and necsora-core
  refuses a module whose `requires` is not met. No global data and no platform permission.
- **Alternatives rejected**: a global registration API with a platform scope; a list in the
  configuration of necsora-identity.

## A scope of its own

- **Decision**: `necsora-identity:setup`, with a customer tenant.
- **Rationale**: with `necsora-identity:admin` a tenant administrator could change declarations,
  against FR-006.

## The declaration is the group

- **Decision**: no table of declarations: a predefined group is a group with a `module`.
- **Rationale**: declarations are per tenant, so the groups themselves say what is declared.

## Withdrawal

- **Decision**: a group left out of the list, or all of a module's on removal, gets `module`
  emptied and the name `<name> (<module>)`, shortened to fit 100 characters, with ` 2`, ` 3`… if
  taken. One `group.updated` each.
- **Rationale**: FR-007.
- **Declaring it again** creates a new, empty predefined group; the old one stays ordinary. So a
  module uninstalled and installed again does not get its members back. The spec does not cover
  this case.

## Concurrency

- **Decision**: the unique constraint settles two setups of the same module at once; the loser
  reads the existing group.
