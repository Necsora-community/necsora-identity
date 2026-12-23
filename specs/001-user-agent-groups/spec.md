# Feature Specification: Groups of users and agents

**Feature Branch**: `001-user-agent-groups`

**Created**: 2026-12-23

**Status**: Draft

**Input**: User description (translated from Italian): "a group is a set of users or agents"

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Create a group and manage its members (Priority: P1)

An administrator creates a group in the tenant, adds people and agents to it, removes them and sees its members.

**Why this priority**: it is the core of the feature and is usable on its own.

**Independent Test**: create a group, add a person and an agent, list the members, remove one.

**Acceptance Scenarios**:

1. **Given** a tenant, **When** the administrator creates a group with a name not yet used, **Then** the group exists and has no members.
2. **Given** a group, **When** an active person and an active agent are added to it, **Then** both appear among the members, distinguishable by kind.
3. **Given** a member, **When** they are removed, **Then** they no longer appear in the group and remain in the tenant.
4. **Given** an existing member, **When** they are added again, **Then** the list does not change and there is no error.

---

### User Story 2 - Know the groups of a person or an agent (Priority: P2)

An application asks which groups a person or an agent belongs to.

**Why this priority**: it lets applications use groups in their own decisions.

**Independent Test**: put a member in two groups and check that the answer reports both.

**Acceptance Scenarios**:

1. **Given** a person in two groups, **When** their groups are requested, **Then** both are returned.
2. **Given** an agent in no group, **When** its groups are requested, **Then** an empty list is returned.

---

### User Story 3 - Rename and delete a group (Priority: P3)

An administrator corrects the name of a group or deletes a group that is no longer needed.

**Why this priority**: maintenance, useful once groups are in use.

**Independent Test**: rename a group, then delete it and check that its members still exist.

**Acceptance Scenarios**:

1. **Given** a group with members, **When** it is renamed, **Then** the members do not change.
2. **Given** a group with members, **When** it is deleted, **Then** it no longer appears and people and agents are unchanged.

### Edge Cases

- Name already used by another group created by the tenant: rejected. In another tenant, or equal to the name of a predefined group: allowed.
- Adding a deactivated person or a revoked agent: rejected.
- Member or group of another tenant: treated as non-existent.
- Group not yet valid or expired: its members can be managed, but it does not count for them.
- Group starting and ending on the same day: it is valid for that day.
- Deactivation of a person: they and the agents they own leave all groups.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: A group MUST be a set of members of a tenant; each member is a person or an agent, and the same group can contain both.
- **FR-002**: Administrators MUST be able to create, rename and delete groups.
- **FR-003**: The name of a group created by the tenant MUST be unique among the groups created by the tenant; the name of a predefined group MUST be unique per module (module and name).
- **FR-004**: Administrators MUST be able to add and remove members.
- **FR-005**: A person or an agent MUST be able to belong to several groups, or to none, and appear only once among the members of each, even when the membership has several origins ([006](../006-group-inheritance/spec.md)).
- **FR-006**: Whoever has read access MUST be able to list the groups, the members of a group and the groups of a member.
- **FR-007**: Deactivating a person and revoking an agent MUST remove them from all groups.
- **FR-008**: A group on its own MUST NOT grant permissions: its members receive them only from the roles and profiles assigned to the group or to the groups it inherits from, with the exception of the modules' `admin` group ([004](../004-default-module-groups/spec.md)). Membership does not widen the scopes of an agent.
- **FR-009**: Creation, change (name and validity dates) and deletion of a group, and direct addition and removal of a member, MUST be notified to other components; inherited memberships are not notified one by one ([006](../006-group-inheritance/spec.md)).
- **FR-010**: Groups MUST be isolated by customer and tenant.
- **FR-011**: Each group MUST belong to exactly one tenant; there are no global or shared groups.
- **FR-012**: Each group MUST have a unique identifier, assigned by the system, which never changes and is never reused.
- **FR-013**: Each group MUST have a name and a validity start date; if not given, it is the day of creation.
- **FR-014**: The validity end date is optional; without it the group does not expire. An end before the start MUST be rejected.
- **FR-015**: Administrators MUST be able to change the validity dates.
- **FR-016**: Outside its validity period a group MUST keep its members and remain visible in the list of groups, but MUST NOT appear among the groups of a member.

### Key Entities

- **Group**: a set of members with a unique identifier, a name, a validity start date and an optional validity end date; it belongs to exactly one tenant.
- **Member**: a person or an agent of the same tenant.
- **Membership**: the link between a member and a group.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: An administrator creates a group and adds a first member to it with two operations.
- **SC-002**: The members of a group and the groups of a member are each obtained with a single request (pagination aside).
- **SC-003**: No deactivated person or revoked agent appears in a group.
- **SC-004**: Introducing groups, on its own, requires no change to the applications that use the component today; removing the current roles, planned in [003](../003-role-permissions/spec.md), does.

## Assumptions

- "Users or agents" means that a group can contain both together.
- Permissions through roles are defined in [Roles and permissions](../003-role-permissions/spec.md).
- A group does not have other groups as members; the link between groups is [inheritance](../006-group-inheritance/spec.md).
- Dates are calendar days (UTC), start and end included.
- The expiry of a group produces no notification.
- A name stays taken even if the group has expired.
- Groups can be administered by the same administrators defined in [003](../003-role-permissions/spec.md); for reading, the current permissions apply, plus membership of the `admin` group of `necsora-identity` ([004](../004-default-module-groups/spec.md)).
