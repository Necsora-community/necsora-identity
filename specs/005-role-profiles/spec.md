# Feature Specification: Profiles

**Feature Branch**: `005-role-profiles`

**Created**: 2026-12-23

**Status**: Draft

**Input**: User description (translated from Italian): "a profile is a set of roles"

**Depends on**: [Roles and permissions](../003-role-permissions/spec.md)

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Assign several roles at once (Priority: P1)

An administrator creates a profile, puts some roles in it and assigns it to a person, an agent or a group.

**Why this priority**: it is the purpose of a profile: not repeating the same assignments.

**Independent Test**: create a profile with two roles, assign it and check the permissions of both.

**Acceptance Scenarios**:

1. **Given** a profile with two roles, **When** it is assigned to a person or an agent, **Then** they hold the permissions of both.
2. **Given** a profile assigned to a valid group, **When** a member is checked, **Then** they hold the permissions of the profile.
3. **Given** an expired or not yet valid profile, **When** an assignee is checked, **Then** the profile grants nothing.

---

### User Story 2 - Change a profile (Priority: P2)

An administrator adds or removes roles and the change applies to everyone the profile is assigned to.

**Why this priority**: it avoids correcting assignments one by one.

**Independent Test**: remove a role from an assigned profile and repeat the check.

**Acceptance Scenarios**:

1. **Given** an assigned profile, **When** a role is added to it, **Then** the permission is held from the next check.
2. **Given** a role also received directly, **When** it is removed from the profile, **Then** the permission remains.

### Edge Cases

- Profile without roles: allowed, grants nothing.
- Deleted profile: its assignments are dropped, the roles remain.
- Deleted role: it leaves all profiles.
- Deleted group: the profile assignments to the group are dropped; the profiles remain.
- Same role in several profiles of a subject: it counts once.
- Role also received directly or from another valid profile: it remains when the profile expires.
- Profile starting and ending on the same day: it is valid for that day.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: A profile MUST be a set of zero or more roles of the same tenant.
- **FR-002**: A profile MUST belong to exactly one tenant and have a unique identifier and a name unique in the tenant.
- **FR-003**: Administrators MUST be able to create, change and delete profiles and manage their roles.
- **FR-004**: Administrators MUST be able to assign a profile to, and remove it from, people, agents and groups.
- **FR-005**: Whoever receives a profile MUST have the permissions of all its roles, according to the content of the profile at the time of the check.
- **FR-006**: A role MUST be able to be in several profiles and also be assigned on its own.
- **FR-007**: For an agent, a profile MUST NOT grant more than its scopes allow.
- **FR-008**: When showing the origin of a permission, the system MUST also indicate the profile.
- **FR-009**: Changes to profiles and assignments MUST be notified to other components.
- **FR-010**: Each profile MUST have a validity start date; if not given, it is the day of creation.
- **FR-011**: The validity end date is optional; an end before the start MUST be rejected.
- **FR-012**: Administrators MUST be able to change the validity dates.
- **FR-013**: Outside its validity period a profile MUST NOT grant permissions, but MUST keep its roles and assignments and remain visible.

### Key Entities

- **Profile**: a set of roles with an identifier, a name, a validity start date and an optional validity end date, belonging to a tenant.
- **Profile assignment**: the link between a profile and a person, an agent or a group.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: An administrator gives a subject all the roles of a profile with a single assignment.
- **SC-002**: A change to a profile applies to 100% of the assignees from the next check.

## Assumptions

- A profile is assigned to the same subjects as a role, and a subject can have more than one.
- A profile contains only roles: no direct permissions and no other profiles.
- Dates are calendar days (UTC), start and end included.
- The expiry of a profile produces no notification.
- Profiles predefined by modules are out of scope.
