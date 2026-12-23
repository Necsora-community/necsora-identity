# Feature Specification: Roles and permissions

**Feature Branch**: `003-role-permissions`

**Created**: 2026-12-23

**Status**: Draft

**Input**: User description (translated from Italian): "a role allows a user, an agent or a group to run a function or see a piece of data"

**Depends on**: [Groups of users and agents](../001-user-agent-groups/spec.md), [Predefined module groups](../002-predefined-module-groups/spec.md)

## Clarifications

### Session 2026-12-23

- Q: Where do the functions, data and roles of a module come from? → A: From the module's own setup. When set up in a tenant, a module that needs identity declares its functions and data there and creates the roles it needs.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Assign a role (Priority: P1)

An administrator defines a role with the functions it allows to run and the data it allows to see, and assigns it to a person, an agent or a group.

**Why this priority**: it is how a permission is granted.

**Independent Test**: create a role with a function, assign it to a person and check that they are authorised, and that a person without a role is not.

**Acceptance Scenarios**:

1. **Given** a role with a function, **When** it is assigned to a person or an agent, **Then** they can run it.
2. **Given** a role assigned to a valid group, **When** a member is checked, **Then** they are authorised.
3. **Given** an assignment, **When** it is removed, **Then** the permission is no longer held, unless it comes from another role.

---

### User Story 2 - Check a permission (Priority: P2)

A module asks whether a subject can run a function or see a piece of data, and applies the answer.

**Why this priority**: without the check, roles have no effect.

**Independent Test**: ask for the same permission for an authorised subject and for an unauthorised one.

**Acceptance Scenarios**:

1. **Given** a subject with no role granting it and outside the module's `admin` group, **When** the permission is checked, **Then** the answer is no.
2. **Given** a subject authorised only through an expired group, **When** the permission is checked, **Then** the answer is no.

---

### User Story 3 - Understand why a subject has a permission (Priority: P3)

An administrator sees the permissions of a subject and which role or group they come from.

**Why this priority**: needed to review and correct assignments.

**Independent Test**: give the same permission directly and through a group and check that both origins appear.

**Acceptance Scenarios**:

1. **Given** a permission received through a group, **When** the administrator looks at the subject's permissions, **Then** they see the role and the group of origin.

### Edge Cases

- Group without members: a role can be assigned to it and applies to whoever joins.
- Deactivated person or revoked agent: no permissions.
- Deleted role: its assignments are dropped.
- Deleted group: the role assignments to the group are dropped; the roles remain.
- Function or data no longer declared by the module: no longer granted.
- Predefined role: administrators assign it, but cannot change, rename or delete it.
- A module withdraws a predefined role or is uninstalled from the tenant: the role becomes ordinary, keeps its assignments and takes the module of origin in its name.
- Role, subject or group of another tenant: treated as non-existent.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: A role MUST belong to exactly one tenant and have a unique identifier and a name; the name of a role created by the tenant MUST be unique among those, the name of a predefined role MUST be unique per module (module and name).
- **FR-002**: A role MUST collect zero or more permissions: run a function or see a piece of data.
- **FR-003**: The permission to see data MUST refer to a type of data (e.g. invoices) and apply to all its items and fields in the tenant.
- **FR-004**: Setting up a module in a tenant MUST declare there the functions and data on which its permissions are granted, and MAY create predefined roles. Repeating the setup, also after an upgrade, MUST bring them in line with the module.
- **FR-005**: Administrators MUST be able to create, change and delete roles, and assign them to or remove them from people, agents and groups.
- **FR-006**: The permissions of a subject MUST be the union of those of the roles received directly and through the valid groups they are a member of, including through [profiles](../005-role-profiles/spec.md).
- **FR-007**: Without a role granting it, a permission MUST be denied, except for members of the module's `admin` group ([004](../004-default-module-groups/spec.md)).
- **FR-008**: For an agent, a role MUST NOT grant more than its scopes allow.
- **FR-009**: The system MUST allow checking a single permission and listing the permissions of a subject with their origin.
- **FR-010**: A revocation or a change MUST apply from the next check.
- **FR-011**: Changes to roles and assignments MUST be notified to other components.
- **FR-012**: The current roles (`owner`, `admin`, `member`, `viewer`) MUST be removed: people no longer have a fixed role, and the obligation to have an active `owner` is dropped.
- **FR-013**: In the transition, the current roles MUST NOT be converted into roles of the new model.
- **FR-014**: A predefined role MUST NOT be changed, renamed or deleted by tenant administrators, who MUST be able to assign it and remove it like any other role.

### Key Entities

- **Role**: a set of permissions with an identifier and a name, belonging to a tenant.
- **Permission**: running a function or seeing data declared by a module.
- **Assignment**: the link between a role and a person, an agent or a group of the same tenant.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: An administrator gives a permission to all members of a group with a single assignment.
- **SC-002**: 100% of the checks without a role granting the permission answer no, except for members of the module's `admin` group.
- **SC-003**: For every permission of a subject it is possible to say where it comes from.
- **SC-004**: A revocation takes effect from the next check in 100% of cases.

## Assumptions

- Roles are created by tenant administrators, or by modules during their setup (predefined roles).
- Roles only grant: there are no explicit denials.
- Roles inside other roles are out of scope.
- This component answers the checks; applying the answer is up to whoever exposes the function or the data.
- Roles and assignments have no validity dates of their own.
- The administrators of a tenant are whoever has the component's administration permission in the token, and the members of the `admin` group of the `necsora-identity` module in that tenant.
- The removal is a breaking change for whoever uses the role of people.
- Single fields and items are out of scope.
