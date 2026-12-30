import { useEffect, useState } from 'react'

import type { MenuGroup } from './menu'

type Screen = { name: string; title: string; path: string }

/** Links to the other components deployed with this one, as the gateway lists them. */
export function useComponentLinks(): MenuGroup[] {
  const [screens, setScreens] = useState<Screen[]>([])

  useEffect(() => {
    let active = true
    Promise.resolve(fetch('/components.json'))
      .then((response) => (response.ok ? response.json() : { items: [] }))
      .then((found: { items?: Screen[] }) => active && setScreens(found.items ?? []))
      .catch(() => {}) // alone, there is nothing to link
    return () => {
      active = false
    }
  }, [])

  return screens
    .filter((s) => s.name !== 'necsora-identity' && s.path.startsWith('/'))
    .map((s) => ({
      id: `component-${s.name}`,
      label: s.title,
      items: [],
      link: { key: `component-${s.name}`, label: s.title, href: s.path },
    }))
}
