# Feature Specification: Group inheritance

**Feature Branch**: `006-group-inheritance`

**Created**: 2026-12-23

**Status**: Draft

**Input**: User description (translated from Italian): "groups can have an inheritance relationship. If two groups are in this relationship, adding a user to one group automatically adds them to the other too. The relationship however is not two-way"

**Depends on**: [Groups of users and agents](../001-user-agent-groups/spec.md), [Roles and permissions](../003-role-permissions/spec.md), [Predefined module groups](../002-predefined-module-groups/spec.md), [admin and users groups](../004-default-module-groups/spec.md), [Profiles](../005-role-profiles/spec.md)

## Clarifications

### Session 2026-12-23

- Q: If A inherits from B and A is expired or not yet valid, do the members of A still appear among the members of B? → A: No. They disappear from B's list until A is valid again; they stay in A.
- Q: When a relation or an addition changes the memberships of several people or agents, must other components be notified of each changed membership? → A: No. Only the relation or the direct addition or removal is notified; receivers read the lists again.
- Q: If A inherits from B and B is expired or not yet valid, does B's member list still show the members inherited from A? → A: Yes. They stay visible like direct members, but B does not count for them.
- Q: Is there a limit to the number of levels in an inheritance chain? → A: Yes, at most 10 levels.
- Q: How many members, inherited ones included, must a single group support without noticeable slowdowns? → A: 10,000, answering within 200 ms in 95% of cases.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Make a group inherit from another (Priority: P1)

An administrator establishes that group A inherits from B: whoever is added to A is also a member of B, but not the other way round.

**Why this priority**: it is the content of the request.

**Independent Test**: create the relation, add one person to A and one to B, and check the members of both groups.

**Acceptance Scenarios**:

1. **Given** A inherits from B, **When** a person or an agent is added to A, **Then** they are also a member of B.
2. **Given** A inherits from B, **When** someone is added to B, **Then** they are not a member of A.
3. **Given** a group A with members, **When** the relation is created, **Then** those members are also in B.
4. **Given** a member of B inherited from A, **When** they are removed from A or the relation is deleted, **Then** they leave B, unless they were added to it directly or are in it by another path.

---

### User Story 2 - Understand where a membership comes from (Priority: P2)

An administrator tells directly added members from inherited ones and sees which group they come from.

**Why this priority**: without the origin one does not know where to act to remove someone.

**Independent Test**: list the members of B with one direct and one inherited member.

**Acceptance Scenarios**:

1. **Given** an inherited member, **When** the members are listed, **Then** the group of origin is shown.
2. **Given** a member of B who is only inherited, **When** someone tries to remove them from B, **Then** the operation is rejected, naming the group of origin.

### Edge Cases

- Chain: if A inherits from B and B from C, whoever is in A is also in C.
- Cycle (B inherits from A when A already inherits from B, even indirectly): rejected.
- A group inherits from itself: rejected.
- A relation that would make a chain longer than 10 levels, also by joining two existing chains: rejected.
- A group inherits from several groups, or several groups from the same one: allowed.
- Inheriting or intermediate group expired or not yet valid: inheritance does not pass through it. Its inherited memberships are not listed in the inherited groups until it is valid again; the group keeps its own members.
- Inherited group expired or not yet valid: it still lists its inherited members, like its direct ones, but does not count for them.
- Deleted group: its relations and the memberships that derived from them are dropped.
- Groups of different tenants: relation rejected.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Administrators MUST be able to create and delete an inheritance relation between two groups of the same tenant.
- **FR-002**: The relation MUST have a direction: if A inherits from B, the members of A are members of B and not the other way round.
- **FR-003**: The relation MUST apply transitively and to people and agents.
- **FR-004**: The system MUST reject any relation that creates a cycle.
- **FR-005**: Inherited memberships MUST always follow the current state of groups and relations, with no manual action.
- **FR-006**: An inherited member MUST receive the same roles, profiles and permissions as a direct member, including those of the `admin` group.
- **FR-007**: Lists of members and of groups MUST distinguish direct and inherited memberships, with the origin.
- **FR-008**: A membership that is only inherited MUST NOT be removable from the inherited group.
- **FR-009**: Inheritance MUST apply only through groups valid on the date of the check, including the group where the membership starts. A membership that starts in, or passes through, a group not valid on that date MUST NOT appear in member lists or in lists of a member's groups. When only the group that receives it is not valid, its member list MUST still show the inherited members, as it does the direct ones, while that group MUST NOT appear among their groups and MUST NOT pass them further on.
- **FR-010**: Creation and deletion of a relation MUST be notified to other components. Inherited memberships that change as a result of a relation or of a direct addition or removal MUST NOT be notified one by one: whoever needs them reads the lists again.
- **FR-011**: A member MUST appear only once in a group, with all their origins. Directly adding someone who is already a member by inheritance MUST record the direct membership, which remains if the inheritance ceases.
- **FR-012**: Removing the direct membership of a member who is also inherited MUST leave them a member by inheritance.
- **FR-013**: A chain of inheritance MUST NOT exceed 10 levels, where each relation counts as one level (at most 11 groups in a chain). The system MUST reject any relation that would exceed the limit.

### Key Entities

- **Inheritance relation**: a directed link between the inheriting group and the inherited group, of the same tenant.
- **Inherited membership**: a membership deriving from a relation, with its group of origin.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A single addition is enough for a member to be in all the inherited groups.
- **SC-002**: After a removal, 100% of the memberships that derived from it are no longer reported from the next check.
- **SC-003**: For every membership it is possible to say whether it is direct or which group it derives from.
- **SC-004**: With up to 10,000 members in a group, direct and inherited together, and a chain of 10 levels, one page of members, the groups of a member and one permission check each answer within 200 ms in 95% of cases.

## Assumptions

- Predefined groups too can inherit and be inherited from.
- Relations are established by tenant administrators; none is created automatically.
- Relations have no validity dates of their own.
- The expiry of a group produces no notification, not even for inherited memberships.
