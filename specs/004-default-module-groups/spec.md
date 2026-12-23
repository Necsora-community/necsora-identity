# Feature Specification: The admin and users groups of each module

**Feature Branch**: `004-default-module-groups`

**Created**: 2026-12-23

**Status**: Draft

**Input**: User description (translated from Italian): "there are two groups present in all modules, the admin and users groups"

**Depends on**: [Predefined module groups](../002-predefined-module-groups/spec.md), [Roles and permissions](../003-role-permissions/spec.md)

## Clarifications

### Session 2026-12-23

- Q: When do the `admin` and `users` groups of a module appear? → A: When the module is set up in the tenant, like its other predefined groups.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Find admin and users for each module (Priority: P1)

For each module set up in it, a tenant has an `admin` group and a `users` group, without the module declaring them and without the administrator creating them.

**Why this priority**: it is the request: every module starts with the same two groups.

**Independent Test**: set up in a tenant a module that declares no groups and check that the tenant has its `admin` and `users`.

**Acceptance Scenarios**:

1. **Given** a module with no declared groups, set up in a tenant, **When** the groups of that tenant are listed, **Then** its `admin` and its `users` appear.
2. **Given** two modules, **When** a person is added to the `admin` of the first, **Then** they are not in the `admin` of the second.
3. **Given** the `admin` or `users` group of a module, **When** someone tries to delete or rename it, **Then** the operation is rejected.
4. **Given** a person in the `admin` group of a module, **When** a permission of that module is checked, **Then** they are authorised; for another module they are not.
5. **Given** an active person nobody added to `users`, **When** the members are listed, **Then** they do not appear.
6. **Given** a person in the `admin` of `necsora-identity` of a tenant, without the administration permission in the token, **When** they create a role in that tenant, **Then** it succeeds; in another tenant it does not.

### Edge Cases

- A module itself declares `admin` or `users`: no second group is created; if it later withdraws the declaration, the group stays predefined.
- A tenant has its own group called `admin` or `users`: it stays distinct from those of the modules.
- Module uninstalled from the tenant: the two groups become ordinary, like other predefined groups, with the module of origin in their name.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Setting up a module in a tenant MUST create there its `admin` group and its `users` group. This includes `necsora-identity` itself.
- **FR-002**: The two groups MUST follow the rules of predefined groups (they are not deleted, not renamed, do not expire) as long as the module is set up in the tenant, whatever it declares or withdraws.
- **FR-003**: The two groups of a module MUST be distinct from those of every other module.
- **FR-004**: The members of a module's `admin` group MUST have, in the tenant, all the permissions of that module, including those declared later, without assigning roles. For an agent the limit of its scopes applies.
- **FR-005**: Only those who are added, people or agents, are members of the `users` group. Membership on its own gives no permissions: they come from the roles and profiles assigned to the group or to the groups it inherits from.
- **FR-006**: The members of the `admin` group of the `necsora-identity` module MUST be able to read and manage, in their own tenant only, groups, inheritance relations, roles, profiles and assignments, including assigning any role to themselves. For an agent the limit of its scopes applies.

### Key Entities

- **Admin group**: predefined group of a module in a tenant, meant for those who administer it.
- **Users group**: predefined group of a module in a tenant, meant for those who use it.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of the modules set up in a tenant have `admin` and `users` there with no other step.
- **SC-002**: Adding a member to these groups does not add them to those of other modules.

## Assumptions

- Each module has its own pair of groups; it is not a single shared pair.
- A module is known in a tenant once it is set up there, even if it declares no groups.
- `users` is the exact name requested, in the plural.
