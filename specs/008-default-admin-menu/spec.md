# Feature Specification: Default admin menu

**Feature Branch**: `008-default-admin-menu`

**Created**: 2026-12-24

**Status**: Draft

**Input**: User description (translated from Italian): "there is a default menu called admin that has the administrator menus under it"

**Depends on**: [Menus by role](../007-role-menus/spec.md), [Default module groups](../004-default-module-groups/spec.md)

## Clarifications

### Session 2026-12-24

- Q: Which items are under `admin`? → A: Those of this component: users, agents, groups, roles, profiles, menu.
- Q: Who sees them? → A: Holders of a predefined administrator role, assigned automatically to the `admin` group.
- Q: Can tenant administrators change the default items? → A: No; they can add their own items under `admin`.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Find the administration menu ready (Priority: P1)

An administrator of a newly set up tenant opens their menu and finds the `admin` item with the administration items under it, without having built anything.

**Why this priority**: it is the purpose of a default menu.

**Independent Test**: set up this module in an empty tenant and ask for the menu of an administrator.

**Acceptance Scenarios**:

1. **Given** a tenant where this module has just been set up, **When** the menu tree is read, **Then** there is one top-level item `admin` with the items for users, agents, groups, roles, profiles and menu under it.
2. **Given** that tenant, **When** an administrator asks for their menu, **Then** `admin` and its items are in it.
3. **Given** that tenant, **When** someone who is not an administrator asks for their menu, **Then** neither `admin` nor its items are in it.
4. **Given** someone outside the `admin` group who is given the administrator role, **When** they ask for their menu, **Then** `admin` and its default items are in it.
5. **Given** a default item, **When** an administrator tries to rename, move or delete it, **Then** the change is rejected.

---

### User Story 2 - Set up again without duplicates (Priority: P2)

The module is set up again, for example after an upgrade, and the default menu is brought up to date.

**Why this priority**: tenants set up before this feature must get the menu too.

**Independent Test**: set up the module twice and check that there is still one `admin` item.

**Acceptance Scenarios**:

1. **Given** a tenant set up before this feature, **When** the module is set up again, **Then** the default menu appears.
2. **Given** a tenant with the default menu, **When** the module is set up again, **Then** no item is duplicated and items added by the tenant are kept.

### Edge Cases

- The tenant already has its own top-level item called `admin`: it is left as it is, and the default one is added beside it.
- A tenant item under `admin` is seen according to its own roles; `admin` is then shown as the way to it, as in 007.
- The module is uninstalled keeping the data: the menu is kept and comes back with the module.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Setting up this module in a tenant MUST create a top-level menu item with the description `admin`.
- **FR-002**: Under `admin` the system MUST create one item for each administration area of this component: users, agents, groups, roles, profiles and menu, each with a conventional URL.
- **FR-003**: The default items MUST carry a predefined administrator role of this component, which the system creates and assigns to the `admin` group of `necsora-identity`. Administrators MUST be able to assign that role to others. Visibility follows the rules of [007](../007-role-menus/spec.md), with no exception.
- **FR-004**: Tenant administrators MUST NOT rename, move or delete the default items, nor change their URL or remove the predefined role from them.
- **FR-005**: Tenant administrators MUST be able to add their own items under `admin`.
- **FR-006**: Setting up the module again MUST create the missing default items without duplicating the existing ones and without removing the tenant's items.

### Key Entities

- **Default menu item**: a menu item created by the system, recognisable as such and protected from changes.
- **Administrator role**: the predefined role of this component carried by the default items.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: After setting up the module, an administrator has the administration menu with no further steps.
- **SC-002**: However many times the module is set up, there is exactly one default `admin` item per tenant.
- **SC-003**: Nobody sees a default item without holding the predefined administrator role.

## Assumptions

- "Administrator menus" means the items used to administer a tenant.
- The default items carry conventional URLs; the pages behind them belong to the calling application.
- Tenants that never set up the module get no default menu.
- Other modules do not add items under `admin`.
- Seeing an item grants no permission: the administrator role only makes the default items visible.
