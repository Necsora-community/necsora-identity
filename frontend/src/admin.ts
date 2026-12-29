import { useEffect, useState } from 'react'

import { createApi, tenantId, unwrap, type TokenSource } from './api/client'

const ADMIN_SCOPE = 'necsora-identity:admin'

/** The scopes of an access token. Not verified: the components check the token on every call. */
export function tokenScopes(token: string | null): string[] {
  try {
    const payload = (token ?? '').split('.')[1].replace(/-/g, '+').replace(/_/g, '/')
    const { scope } = JSON.parse(atob(payload)) as { scope?: unknown }
    return typeof scope === 'string' ? scope.split(' ') : []
  } catch {
    return []
  }
}

/**
 * Whether the signed-in user is an administrator, with the rule of necsora-identity: its admin
 * scope, or being in its `admin` group. False until known, and when it cannot be known.
 */
export async function isAdmin(token: TokenSource, userId: string | null): Promise<boolean> {
  if (tokenScopes(await token()).includes(ADMIN_SCOPE)) return true
  if (!userId) return false
  const { items } = await unwrap(
    createApi(token).identity.GET('/v1/tenants/{tenantId}/members/{member_id}/groups', {
      params: { path: { tenantId, member_id: userId }, query: { limit: 200 } },
    }),
  )
  return items.some((g) => g.name === 'admin' && g.module === 'necsora-identity')
}

export function useIsAdmin(token: TokenSource, userId: string | null) {
  const [admin, setAdmin] = useState(false)

  useEffect(() => {
    let active = true
    isAdmin(token, userId)
      .then((value) => active && setAdmin(value))
      .catch(() => active && setAdmin(false))
    return () => {
      active = false
    }
  }, [token, userId])

  return admin
}
