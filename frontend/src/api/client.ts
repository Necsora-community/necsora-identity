import createClient, { type Middleware } from 'openapi-fetch'

import type { paths as Core } from './core'
import type { components, paths as Identity } from './identity'
import type { paths as Register } from './modules'

// Types generated from the OpenAPI files: `make api-types`
export type User = components['schemas']['UserOut']
export type Group = components['schemas']['GroupOut']
export type Member = components['schemas']['GroupMemberItem']
export type AgentClient = components['schemas']['AgentClientOut']

export type TokenSource = () => Promise<string | null>

/** The application tenant used in the paths of multi-tenant components. */
export const tenantId = import.meta.env.VITE_TENANT_ID || 'demo'

// Locally /api goes through the Vite proxy to the gateway. When the gateway serves the frontend
// itself, VITE_API_URL is "/". Each component is under its gateway route.
const root = (import.meta.env.VITE_API_URL || '/api').replace(/\/$/, '')
const origin = () => (root.startsWith('http') ? '' : window.location.origin)

export function createApi(token: TokenSource) {
  const auth: Middleware = {
    async onRequest({ request }) {
      const jwt = await token()
      if (jwt) request.headers.set('Authorization', `Bearer ${jwt}`)
      return request
    },
  }
  const options = (route: string) => ({
    baseUrl: `${origin()}${root}${route}`,
    // resolved at every call (tests replace fetch)
    fetch: (request: Request) => globalThis.fetch(request),
  })
  const core = createClient<Core>(options('/app'))
  const identity = createClient<Identity>(options('/identity'))
  const register = createClient<Register>(options('/modules'))
  register.use(auth)
  core.use(auth)
  identity.use(auth)
  return { core, identity, register }
}

export type Api = ReturnType<typeof createApi>

/** The body of a successful answer; anything else is thrown with its status. */
export async function unwrap<T>(call: Promise<{ data?: T; response: Response }>): Promise<T> {
  const { data, response } = await call
  if (!response.ok || data === undefined) throw new Error(`HTTP ${response.status}`)
  return data
}
