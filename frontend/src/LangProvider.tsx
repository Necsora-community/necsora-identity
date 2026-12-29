import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'

import { LangContext, translate, type Lang } from './i18n'

const STORAGE_KEY = 'lang'

// The chosen language stays in the browser; without a choice (or storage) it is Italian.
function initialLang(): Lang {
  try {
    const stored = localStorage.getItem(STORAGE_KEY)
    if (stored === 'it' || stored === 'en') return stored
  } catch {
    // storage unavailable (private browsing, blocked data): use the default
  }
  return 'it'
}

export default function LangProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>(initialLang)

  const setLang = useCallback((next: Lang) => {
    setLangState(next)
    try {
      localStorage.setItem(STORAGE_KEY, next)
    } catch {
      // the choice still holds for this session
    }
  }, [])

  useEffect(() => {
    document.documentElement.lang = lang
  }, [lang])

  const value = useMemo(() => ({ lang, setLang, t: translate(lang) }), [lang, setLang])
  return <LangContext.Provider value={value}>{children}</LangContext.Provider>
}
