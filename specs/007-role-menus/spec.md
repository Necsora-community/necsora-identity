# Feature Specification: Menus by role

**Feature Branch**: `007-role-menus`

**Created**: 2026-12-24

**Status**: Draft

**Input**: User description (translated from Italian): "the module lets you add menus and assign a role to each menu. Whoever holds that role can see that menu. A menu is a tree structure, so it has a parent, a description, notes and a URL that it calls"

**Depends on**: [Roles and permissions](../003-role-permissions/spec.md), [Profiles](../005-role-profiles/spec.md), [Group inheritance](../006-group-inheritance/spec.md)

## Clarifications

### Session 2026-12-24

- Q: Who adds menu items? → A: Only tenant administrators.
- Q: How many roles can an item have? → A: Several; holding any one of them is enough.
- Q: Is an item visible under a parent whose roles the subject does not hold? → A: Yes, the parent is shown so that the item can be reached.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Build the menu tree (Priority: P1)

An administrator adds menu items, each with a description, notes, the URL it calls and, except for top-level items, a parent item.

**Why this priority**: without the tree there is nothing to show or restrict.

**Independent Test**: create a top-level item and a child of it, then read the tree back and check structure and contents.

**Acceptance Scenarios**:

1. **Given** an empty tenant, **When** an administrator creates an item without a parent, **Then** it is a top-level item.
2. **Given** an item, **When** an administrator creates another with it as parent, **Then** the second appears under the first.
3. **Given** an item with descendants, **When** the administrator tries to move it under itself or under one of its descendants, **Then** the change is rejected.
4. **Given** an item with children, **When** the administrator tries to delete it, **Then** the deletion is rejected until the children are moved or deleted.

---

### User Story 2 - See my menu (Priority: P1)

An application asks which menu a person or an agent can see and receives the tree limited to what their roles allow.

**Why this priority**: it is the purpose of assigning roles to menu items.

**Independent Test**: give two items different roles, give a person one of them and check that their tree has only the matching item.

**Acceptance Scenarios**:

1. **Given** an item with a role, **When** someone holding that role asks for their menu, **Then** the item is in it.
2. **Given** an item with a role, **When** someone not holding it asks for their menu, **Then** the item is not in it.
3. **Given** a role received through a group, an inherited group or a profile, all valid today, **When** the holder asks for their menu, **Then** the item is in it.
4. **Given** an item with two roles, **When** someone holding only one of them asks for their menu, **Then** the item is in it.
5. **Given** a visible item under a parent whose roles the subject does not hold, **When** they ask for their menu, **Then** the parent is in it too, only as the way to the item, without its URL.
6. **Given** a role that has just been taken away, **When** the menu is asked for again, **Then** the item is no longer in it.

---

### User Story 3 - Change who sees an item (Priority: P2)

An administrator adds roles to a menu item or removes them.

**Why this priority**: the organisation changes after the tree is built.

**Independent Test**: replace the role of an item and check the menus of a holder of the old role and of a holder of the new one.

**Acceptance Scenarios**:

1. **Given** an item with a role, **When** the administrator removes it and adds another, **Then** the next menus follow the new role.
2. **Given** an item with a role, **When** the administrator removes its last role, **Then** nobody sees it, unless as the way to a visible item.

### Edge Cases

- Item without a role: it is shown only as the way to a visible item below it.
- Item without a URL: allowed, it only groups other items.
- Deleted role: the item stays, without that role.
- Deactivated person or revoked agent: their menu is empty.
- Parent, item or role of another tenant: treated as non-existent.
- A move that would make the tree deeper than 10 levels is rejected.
- Visible item several levels down: every one of its ancestors is shown.
- Item whose URL the subject may not see, shown as the way to a child: the URL is left out.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: A menu item MUST belong to exactly one tenant and have a unique identifier, a description, optional notes, an optional URL and an optional parent.
- **FR-002**: The description is the text shown for the item and MUST be present.
- **FR-003**: The parent MUST be an item of the same tenant; the items MUST form trees without cycles, at most 10 levels deep.
- **FR-004**: Items with the same parent MUST be returned in an order chosen by administrators.
- **FR-005**: Menu items MUST be created, changed, moved and deleted by tenant administrators only.
- **FR-006**: An item with children MUST NOT be deleted.
- **FR-007**: Administrators MUST be able to assign to an item, and remove from it, zero or more roles of the same tenant.
- **FR-008**: A person or an agent MUST see an item if they hold at least one of its roles, directly or through a valid group, inheritance or a valid profile. They MUST also see every ancestor of such an item, without the URL of the ancestors whose roles they do not hold.
- **FR-009**: The system MUST return, for a given person or agent, the tree of the items they can see, with description, URL and order.
- **FR-010**: Administrators MUST be able to read the whole tree, with notes and assigned roles.
- **FR-011**: A change to items, roles or assignments MUST apply from the next request.
- **FR-012**: Changes to menu items and their roles MUST be notified to other components.

### Key Entities

- **Menu item**: a node of a tenant's menu, with a description, notes, a URL, a position among its siblings and an optional parent item.
- **Menu role**: the link between a menu item and a role of the same tenant.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: An application obtains the whole menu of a person with a single request.
- **SC-002**: 100% of the items in a returned menu are items for which the subject holds a role, or ancestors of such items shown only to reach them.
- **SC-003**: A change of role assignment is reflected in the next menu requested.
- **SC-004**: With a tree of 500 items, a person receives their menu in under 1 second.

## Assumptions

- Modules do not add menu items during their setup.
- Seeing a menu item does not grant any permission: whoever serves the URL still checks permissions.
- The system stores the URL as given and does not call it or verify that it works.
- Each tenant has its own menu; several top-level items are allowed.
- Being an administrator does not by itself add items to one's own menu; only roles do.
- The scopes of an agent do not restrict which items it sees.
- Descriptions are in a single language.
- Drawing the menu on screen is up to the calling application.
