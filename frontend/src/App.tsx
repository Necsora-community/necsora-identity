import { ClerkProvider, SignIn, useAuth, useClerk, useUser } from '@clerk/react'
import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'

import Account from './Account'
import { useIsAdmin } from './admin'
import Agents from './Agents'
import { config } from './config'
import { createApi, tenantId, type TokenSource } from './api/client'
import { useComponentLinks } from './components'
import AppShell, { ACCOUNT_SECTION, HOME_SECTION } from './AppShell'
import Credentials from './Credentials'
import { useI18n } from './i18n'
import Groups from './Groups'
import LangProvider from './LangProvider'
import Menu from './Menu'
import { buildMenu, useMenu } from './menu'
import Profiles from './Profiles'
import Roles from './Roles'
import ThemeProvider from './ThemeProvider'
import { useAvatar } from './useAvatar'
import Users from './Users'

const clerkKey = config.clerkPublishableKey || undefined

// Name of the Clerk JWT template that adds the claims the components need (see the README)
const clerkTemplate = config.clerkJwtTemplate || undefined

const noToken: TokenSource = () => Promise.resolve(null)

export default function App() {
  return (
    <LangProvider>
      <ThemeProvider>
        {clerkKey ? (
          // signing in and out stays on this page, not at the root of the host
          <ClerkProvider publishableKey={clerkKey} afterSignOutUrl={window.location.pathname}>
            <ClerkSession />
          </ClerkProvider>
        ) : (
          <Workspace token={noToken} isAdmin />
        )}
      </ThemeProvider>
    </LangProvider>
  )
}

// With Clerk, every call to the backend carries the Clerk token as a Bearer token.
function ClerkSession() {
  const { isLoaded, isSignedIn, getToken } = useAuth()
  const { signOut } = useClerk()
  const { user } = useUser()
  const token = useCallback(() => getToken({ template: clerkTemplate }), [getToken])
  const registration = useRegistration(token, Boolean(isSignedIn))

  if (!isLoaded) return <main className="shell">…</main>
  if (!isSignedIn) {
    return (
      <main className="shell narrow">
        <SignIn routing="hash" fallbackRedirectUrl={window.location.pathname} />
      </main>
    )
  }
  if (!registration) return <main className="shell">…</main>
  return (
    <SignedIn
      userId={registration.userId}
      userName={user?.fullName ?? user?.primaryEmailAddress?.emailAddress ?? ''}
      token={token}
      onLogout={() => void signOut()}
      credentials={<Credentials />}
    />
  )
}

// The menu of the administration is for administrators only.
function SignedIn(props: Omit<WorkspaceProps, 'isAdmin'> & { userId: string | null }) {
  const isAdmin = useIsAdmin(props.token, props.userId)
  return <Workspace {...props} isAdmin={isAdmin} />
}

// Whoever signs in becomes a user of necsora-identity (or is linked to the one with their email).
// The app opens even if this fails, for example when the token carries no verified email.
function useRegistration(token: TokenSource, signedIn: boolean) {
  const [result, setResult] = useState<{ userId: string | null } | null>(null)

  useEffect(() => {
    if (!signedIn) return
    let active = true
    createApi(token)
      .identity.PUT('/v1/tenants/{tenantId}/me', { params: { path: { tenantId } } })
      .then(({ data }) => data?.id ?? null)
      .catch(() => null)
      .then((userId) => active && setResult({ userId }))
    return () => {
      active = false
      setResult(null)
    }
  }, [token, signedIn])

  return result
}

type WorkspaceProps = {
  /** Absent without sign-in; null for a user identity does not know. */
  userId?: string | null
  userName?: string
  token: TokenSource
  /** Without sign-in everything is open, the administration too. */
  isAdmin: boolean
  onLogout?: () => void
  credentials?: ReactNode
}

function Workspace({ userId, userName, token, isAdmin, onLogout, credentials }: WorkspaceProps) {
  const { t } = useI18n()
  const api = useMemo(() => createApi(token), [token])
  const admin = [
    { id: 'users', label: t('section.users') },
    { id: 'agents', label: t('section.agents') },
    { id: 'groups', label: t('section.groups') },
    { id: 'roles', label: t('section.roles') },
    { id: 'profiles', label: t('section.profiles') },
    { id: 'menu', label: t('section.menu') },
  ]
  const custom = useMenu(api, userId)
  // The paths a menu item can use to open a screen of the app
  const screens: Record<string, string> = { '/': HOME_SECTION, '/account': ACCOUNT_SECTION }
  if (isAdmin) for (const s of admin) screens[`/admin/${s.id}`] = s.id
  const administration = isAdmin
    ? { id: 'admin', label: t('menu.admin'), items: admin.map((s) => ({ key: s.id, label: s.label, section: s.id })) }
    : null
  const components = useComponentLinks()
  const menu = config.adminOnly
    ? buildMenu([], administration, screens)
    : [...components, ...buildMenu(custom.entries, administration, screens)]
  // #/admin/<screen> opens that screen, so that other applications can link it. Only for who
  // sees the screen in the menu: administrators are known a moment after the start
  const [chosen, setSection] = useState<string | null>(null)
  const linked = window.location.hash.match(/^#\/admin\/(\w+)$/)?.[1]
  const section = chosen ?? (isAdmin && admin.some((s) => s.id === linked) ? linked! : HOME_SECTION)
  const avatar = useAvatar(api)
  const name = userName ?? t('user.local')
  const titles: Record<string, string> = { [HOME_SECTION]: t('section.home'), [ACCOUNT_SECTION]: t('settings.profile') }
  const title = titles[section] ?? admin.find((s) => s.id === section)?.label

  return (
    <AppShell
      userName={name}
      compact={Boolean(config.adminOnly)}
      menu={menu}
      active={section}
      photo={avatar.url}
      title={title ?? ''}
      onSelect={(id) => {
        // from here on the address no longer says which screen is shown
        window.history.replaceState(null, '', window.location.pathname)
        setSection(id)
      }}
      onLogout={onLogout}
    >
      {section === 'menu' ? (
        <Menu api={api} onChange={custom.reload} />
      ) : section === 'roles' ? (
        <Roles api={api} onChange={custom.reload} />
      ) : section === 'groups' ? (
        <Groups api={api} onChange={custom.reload} />
      ) : section === 'profiles' ? (
        <Profiles api={api} />
      ) : section === 'agents' ? (
        <Agents api={api} />
      ) : section === ACCOUNT_SECTION ? (
        <Account userName={name} avatar={avatar} credentials={credentials} />
      ) : section === 'users' ? (
        <Users api={api} />
      ) : null}
    </AppShell>
  )
}
