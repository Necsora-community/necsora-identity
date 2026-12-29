import { useCallback, useEffect, useState } from 'react'

import { tenantId, unwrap, type Api } from './api/client'
import type { components } from './api/identity'

type Entry = Pick<components['schemas']['MenuEntry'], 'id' | 'parentId' | 'description' | 'url'>

/** A line of a menu of the top bar: it opens a screen, follows a link, or is only a title. */
export type MenuLink = { key: string; label: string; section?: string; href?: string; depth?: number }

/** An entry of the top bar: a submenu, or a single link. */
export type MenuGroup = { id: string; label: string; items: MenuLink[]; link?: MenuLink }

// The items necsora-identity creates in every tenant: `admin`, with one item for each area.
const AREAS = ['users', 'agents', 'groups', 'roles', 'profiles', 'menu']

/**
 * The top bar: the administration screens of the app, then the items of the menu of
 * necsora-identity. The default items of identity are those screens, so they are not repeated, and
 * what was added under its `admin` item joins the administration.
 *
 * @param entries the menu, depth first
 * @param screens the path of each screen: an item with that URL opens it
 */
export function buildMenu(
  entries: Entry[],
  admin: MenuGroup | null,
  screens: Record<string, string>,
): MenuGroup[] {
  const adminId = entries.find((e) => !e.parentId && e.description === 'admin' && !e.url)?.id
  const isDefault = (e: Entry) =>
    e.parentId === adminId && AREAS.includes(e.description) && e.url === `/admin/${e.description}`

  const link = (e: Entry, depth: number): MenuLink => {
    const base = { key: e.id, label: e.description, depth }
    if (!e.url) return base
    return Object.hasOwn(screens, e.url) ? { ...base, section: screens[e.url] } : { ...base, href: e.url }
  }
  const below = (id: string, depth: number): MenuLink[] =>
    entries
      .filter((e) => e.parentId === id && !(adminId && isDefault(e)))
      .flatMap((e) => [link(e, depth), ...below(e.id, depth + 1)])

  let administration = admin
  const groups: MenuGroup[] = []
  for (const top of entries.filter((e) => !e.parentId)) {
    const items = below(top.id, 0)
    if (top.id === adminId) {
      if (!items.length) continue
      const group = administration ?? { id: 'admin', label: '', items: [] }
      administration = { ...group, label: group.label || top.description, items: [...group.items, ...items] }
    } else if (items.length) {
      // An item with a URL and items under it is also the first line of its own submenu
      groups.push({ id: top.id, label: top.description, items: top.url ? [link(top, 0), ...items] : items })
    } else {
      groups.push({ id: top.id, label: top.description, items: [], link: link(top, 0) })
    }
  }
  return administration ? [...groups, administration] : groups
}

/**
 * The menu of the signed-in user. Without sign-in (`userId` undefined) everything is open, so it
 * is the whole menu; `null` is a user unknown to identity, with no menu.
 */
export function useMenu(api: Api, userId: string | null | undefined) {
  const [entries, setEntries] = useState<Entry[]>([])
  const [version, setVersion] = useState(0)

  useEffect(() => {
    if (userId === null) return
    let active = true
    const load =
      userId === undefined
        ? unwrap(api.identity.GET('/v1/tenants/{tenantId}/menu-items', { params: { path: { tenantId } } }))
        : unwrap(
            api.identity.GET('/v1/tenants/{tenantId}/subjects/{subject_id}/menu', {
              params: { path: { tenantId, subject_id: userId } },
            }),
          )
    // The app is usable without it: the administration does not depend on this menu
    load.then((menu) => active && setEntries(menu.items)).catch(() => active && setEntries([]))
    return () => {
      active = false
    }
  }, [api, userId, version])

  const reload = useCallback(() => setVersion((v) => v + 1), [])
  return { entries, reload }
}
