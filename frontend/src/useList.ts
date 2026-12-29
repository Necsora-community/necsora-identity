import { useCallback, useEffect, useState } from 'react'

/** A list loaded from the API, with the failure of the last load. */
export function useList<T>(load: () => Promise<{ items: T[] }>) {
  const [items, setItems] = useState<T[]>([])
  const [failed, setFailed] = useState(false)
  const [version, setVersion] = useState(0)

  useEffect(() => {
    let active = true
    load()
      .then((page) => {
        if (!active) return
        setItems(page.items)
        setFailed(false)
      })
      .catch(() => active && setFailed(true))
    return () => {
      active = false
    }
  }, [load, version])

  const reload = useCallback(() => setVersion((v) => v + 1), [])
  return { items, failed, reload }
}
