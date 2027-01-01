import { useEffect, useRef, useState, type ReactNode } from 'react'

import { appName } from './app'
import { initials } from './avatar'
import { LANGUAGES, useI18n } from './i18n'
import type { MenuGroup, MenuLink } from './menu'
import { useTheme } from './theme'

// The page of the signed-in user: reached from the photo and the settings, not from the main menu.
export const ACCOUNT_SECTION = 'account'

// The empty page the app opens on: reached again from the name of the app.
export const HOME_SECTION = 'home'

type Props = {
  userName: string
  /** No name of the app and no settings button: the settings open from the photo. */
  compact: boolean
  menu: MenuGroup[]
  active: string
  title: string
  /** Data URL of the profile photo; the initials are shown without it. */
  photo: string | null
  onSelect: (id: string) => void
  /** Absent when the app runs without sign-in. */
  onLogout?: () => void
  children: ReactNode
}

// The frame of the app: top bar (menu, notifications, settings and photo) and content area.
export default function AppShell({ userName, compact, menu, active, title, photo, onSelect, onLogout, children }: Props) {
  const { t, lang, setLang } = useI18n()
  const { theme, setTheme } = useTheme()
  const [open, setOpen] = useState<string | null>(null)
  const headerRef = useRef<HTMLElement>(null)

  // The dropdown closes with Esc or a click outside.
  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') return
      // Give the focus back to the button that opened the menu.
      headerRef.current?.querySelector<HTMLElement>('[aria-expanded="true"]')?.focus()
      setOpen(null)
    }
    const onDown = (e: MouseEvent) => {
      if (!(e.target as Element).closest('.menu-anchor')) setOpen(null)
    }
    document.addEventListener('keydown', onKey)
    document.addEventListener('mousedown', onDown)
    return () => {
      document.removeEventListener('keydown', onKey)
      document.removeEventListener('mousedown', onDown)
    }
  }, [open])

  const toggle = (id: string) => setOpen(open === id ? null : id)
  const openAccount = () => {
    setOpen(null)
    onSelect(ACCOUNT_SECTION)
  }
  // A line of the main menu: a screen of the app, a link, or only the title of what is under it.
  const entry = (link: MenuLink, className: string) => {
    const style = link.depth ? { paddingLeft: 16 + link.depth * 14 } : undefined
    const select = () => setOpen(null)
    if (link.section) {
      return (
        <button
          key={link.key}
          className={className}
          style={style}
          aria-current={link.section === active ? 'page' : undefined}
          onClick={() => {
            select()
            onSelect(link.section!)
          }}
        >
          {link.label}
        </button>
      )
    }
    if (link.href) {
      // Another site opens in its own tab, and learns nothing of this one
      const external = /^https?:/i.test(link.href)
      return (
        <a
          key={link.key}
          className={className}
          style={style}
          href={link.href}
          target={external ? '_blank' : undefined}
          rel={external ? 'noopener noreferrer' : undefined}
          onClick={select}
        >
          {link.label}
        </a>
      )
    }
    return (
      <span key={link.key} className={`${className} menu-title`} style={style}>
        {link.label}
      </span>
    )
  }
  const picture = photo ? <img className="avatar-img" src={photo} alt="" /> : initials(userName)

  return (
    <div className="app">
      <header className="app-header" ref={headerRef}>
        {!compact && (
          <button
            className="app-name"
            aria-current={active === HOME_SECTION ? 'page' : undefined}
            onClick={() => {
              setOpen(null)
              onSelect(HOME_SECTION)
            }}
          >
            {appName}
          </button>
        )}
        <nav aria-label={t('nav.label')} className="app-nav">
          {menu.map((group) =>
            group.link ? (
              entry(group.link, 'nav-btn')
            ) : (
              <div key={group.id} className="menu-anchor">
                <button
                  className="nav-btn"
                  aria-expanded={open === group.id}
                  aria-current={group.items.some((s) => s.section === active) ? 'true' : undefined}
                  onClick={() => toggle(group.id)}
                >
                  {group.label}
                  <span aria-hidden="true">▾</span>
                </button>
                {open === group.id && (
                  <div className="dropdown submenu">{group.items.map((link) => entry(link, 'dd-item'))}</div>
                )}
              </div>
            ),
          )}
        </nav>

        <div className="app-actions">
          <div className="menu-anchor">
            <button
              className="icon-btn"
              aria-label={t('notifications.title')}
              aria-expanded={open === 'notifications'}
              onClick={() => toggle('notifications')}
            >
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9" />
                <path d="M10.3 21a1.94 1.94 0 0 0 3.4 0" />
              </svg>
            </button>
            {open === 'notifications' && (
              <div className="dropdown notifications">
                <div className="dropdown-head">{t('notifications.title')}</div>
                <p className="muted dropdown-empty">{t('notifications.empty')}</p>
              </div>
            )}
          </div>

          <div className="menu-anchor">
            <button
              className={compact ? 'icon-btn avatar' : 'icon-btn'}
              aria-label={t('settings.title')}
              aria-current={compact && active === ACCOUNT_SECTION ? 'page' : undefined}
              aria-expanded={open === 'settings'}
              onClick={() => toggle('settings')}
            >
              {compact ? (
                picture
              ) : (
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z" />
                  <circle cx="12" cy="12" r="3" />
                </svg>
              )}
            </button>
            {open === 'settings' && (
              <div className="dropdown settings">
                <div className="dropdown-user">
                  <span className="avatar" aria-hidden="true">
                    {picture}
                  </span>
                  <strong>{userName}</strong>
                </div>
                <div className="dropdown-group">
                  <button className="dd-item" onClick={openAccount}>
                    {t('settings.profile')}
                  </button>
                </div>
                <div className="dropdown-group" role="group" aria-label={t('settings.language')}>
                  {LANGUAGES.map((l) => (
                    <button
                      key={l.id}
                      className="dd-item lang-option"
                      aria-pressed={l.id === lang}
                      onClick={() => setLang(l.id)}
                    >
                      {l.name}
                    </button>
                  ))}
                </div>
                <button className="dd-item" onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')}>
                  {t(theme === 'dark' ? 'settings.theme.light' : 'settings.theme.dark')}
                </button>
                {onLogout && (
                  <button className="dd-item danger" onClick={onLogout}>
                    {t('settings.logout')}
                  </button>
                )}
              </div>
            )}
          </div>

          {!compact && (
            <button
              className="icon-btn avatar"
              aria-label={t('settings.profile')}
              aria-current={active === ACCOUNT_SECTION ? 'page' : undefined}
              onClick={openAccount}
            >
              {picture}
            </button>
          )}
        </div>
      </header>

      <main className="app-main">
        <div className="page-title">
          <h1>{title}</h1>
        </div>
        {children}
      </main>
    </div>
  )
}
