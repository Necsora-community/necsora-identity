# Feature Specification: Predefined module groups

**Feature Branch**: `002-predefined-module-groups`

**Created**: 2026-12-23

**Status**: Draft

**Input**: User description (translated from Italian): "each module can have predefined groups that always exist and cannot be deleted"

**Depends on**: [Groups of users and agents](../001-user-agent-groups/spec.md)

## Clarifications

### Session 2026-12-23

- Q: How does a module declare its predefined groups? → A: In its own setup. The application installs modules in dependency order; a module that needs identity checks that it is there and, when set up in a tenant, creates what it needs in that tenant.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Find the predefined groups ready to use (Priority: P1)

When a module is set up in a tenant, it declares its predefined groups there. They exist without the administrator creating them, and the administrator adds people and agents to them.

**Why this priority**: it lets the module rely on its groups from the first use.

**Independent Test**: set up a module that declares a group in a tenant, find the group there and add a member to it.

**Acceptance Scenarios**:

1. **Given** a module set up in a tenant with a declared group, **When** the groups of that tenant are listed, **Then** the group appears, marked as predefined and with its module; in a tenant where the module was never set up it does not appear.
2. **Given** a predefined group, **When** an administrator adds or removes a member, **Then** the change applies only to that tenant.

---

### User Story 2 - Predefined groups are protected (Priority: P2)

Nobody can delete or rename a predefined group.

**Why this priority**: it is the requested guarantee: the group always exists.

**Independent Test**: try to delete and to rename a predefined group.

**Acceptance Scenarios**:

1. **Given** a predefined group, **When** an administrator tries to delete it, **Then** the operation is rejected with the reason and the group stays as it was.
2. **Given** a predefined group, **When** an administrator tries to rename it, **Then** the operation is rejected.

### Edge Cases

- Two modules declare the same name: they are two distinct groups.
- A tenant already has its own group with the same name: the two stay distinct and the tenant's group does not change.
- The predefined group is left without members: it keeps existing.
- A module withdraws the declaration or is uninstalled from the tenant: the group becomes ordinary, keeps its members, takes the module of origin in its name and can be deleted.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: A module MUST be able to declare zero or more predefined groups.
- **FR-002**: Setting up a module in a tenant MUST create in that tenant the predefined groups it declares, with no action by the administrator. Repeating the setup, also after an upgrade, MUST bring them in line with the current declarations.
- **FR-003**: A predefined group MUST NOT be deletable or renamable as long as the module declares it.
- **FR-004**: Administrators MUST be able to manage the members of predefined groups like those of other groups.
- **FR-005**: Each predefined group MUST be identified by the pair of module and name, and be recognisable as predefined.
- **FR-006**: Tenant administrators MUST NOT be able to create or change the declarations of modules; only a module's setup can.
- **FR-007**: When a module withdraws a declaration (except `admin` and `users` of a module that is still set up in the tenant, see [004](../004-default-module-groups/spec.md)), the group MUST become ordinary without losing its members; its name MUST include the module of origin and remain unique among the tenant's groups; from then on its dates can be changed.
- **FR-008**: Declaring the same group more than once MUST NOT duplicate it or alter its members.
- **FR-009**: A predefined group MUST always be valid: it has no end date and its dates cannot be changed.

### Key Entities

- **Module**: a part of an application that uses groups.
- **Declaration**: module and name of a predefined group, in one tenant.
- **Predefined group**: a group of a single tenant, born from the setup of a module; different tenants have distinct groups, each with its own members.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: After a module is set up in a tenant, 100% of its predefined groups are available there with no other step.
- **SC-002**: 100% of the attempts to delete or rename a predefined group are rejected.
- **SC-003**: No member is lost when a module repeats or withdraws a declaration.

## Assumptions

- "Module" means a component of the application (for example a Necsora component).
- Declarations are made by modules during setup, not by tenant administrators.
- The application knows the dependencies between modules and installs them in order, identity before the modules that need it.
- Predefined groups start with no members; automatic enrolment is out of scope.
- Deactivation and revocation remove members from predefined groups too.
- This feature adds an exception to the ability to rename and delete groups given in 001.
