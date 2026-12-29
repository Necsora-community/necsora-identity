import { expect, it } from 'vitest'

import { buildMenu, type MenuGroup } from './menu'

const item = (id: string, parentId: string | null, description: string, url: string | null = null) => ({
  id,
  parentId,
  description,
  url,
})
const admin: MenuGroup = { id: 'admin', label: 'Admin', items: [{ key: 'users', label: 'Users', section: 'users' }] }
const defaults = [item('a', null, 'admin'), item('au', 'a', 'users', '/admin/users')]

it('does not repeat the default items of identity', () => {
  expect(buildMenu(defaults, admin, {})).toEqual([admin])
  expect(buildMenu(defaults, null, {})).toEqual([])
})

it('adds to the administration what was put under its default item', () => {
  const [group] = buildMenu([...defaults, item('x', 'a', 'Logs', '/logs')], admin, {})
  expect(group.items.map((i) => i.label)).toEqual(['Users', 'Logs'])
})

it('shows the other items as submenus, screens or links', () => {
  const entries = [
    item('s', null, 'Sales', '/sales'),
    item('o', 's', 'Orders'),
    item('n', 'o', 'New', 'https://example.com/new'),
    item('h', null, 'Start', '/'),
    ...defaults,
  ]
  const [sales, start, last] = buildMenu(entries, admin, { '/': 'home' })

  expect(sales.items).toEqual([
    { key: 's', label: 'Sales', depth: 0, href: '/sales' },
    { key: 'o', label: 'Orders', depth: 0 },
    { key: 'n', label: 'New', depth: 1, href: 'https://example.com/new' },
  ])
  expect(start.link).toEqual({ key: 'h', label: 'Start', depth: 0, section: 'home' })
  expect(last).toBe(admin)
})
