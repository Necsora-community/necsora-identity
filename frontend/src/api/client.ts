import createClient, { type Middleware } from 'openapi-fetch'

import { config } from '../config'
import type { components, paths as Identity } from './identity'

// Types generated from the OpenAPI files: `make api-types`
export type User = components['schemas']['UserOut']
export type Group = components['schemas']['GroupOut']
export type Member = components['schemas']['GroupMemberItem']
export type AgentClient = components['schemas']['AgentClientOut']

export type TokenSource = () => Promise<string | null>

/** The application tenant used in the paths of multi-tenant components. */
export const tenantId = config.tenantId || 'demo'

// Locally /api goes through the Vite proxy to the gateway. When the gateway serves the frontend
// itself, VITE_API_URL is "/". Each component is under its gateway route.
// A relative VITE_API_URL is relative to the page, which may be under a gateway path
const root = () => new URL(config.apiUrl || '/api', document.baseURI).href.replace(/\/$/, '')

export function createApi(token: TokenSource) {
  const auth: Middleware = {
    async onRequest({ request }) {
      const jwt = await token()
      if (jwt) request.headers.set('Authorization', `Bearer ${jwt}`)
      return request
    },
  }
  const options = (route: string) => ({
    baseUrl: `${root()}${route}`,
    // resolved at every call (tests replace fetch)
    fetch: (request: Request) => globalThis.fetch(request),
  })
  const identity = createClient<Identity>(options(config.identityRoute ?? '/identity'))
  identity.use(auth)
  return { identity }
}

export type Api = ReturnType<typeof createApi>

/** The body of a successful answer; anything else is thrown with its status. */
export async function unwrap<T>(call: Promise<{ data?: T; response: Response }>): Promise<T> {
  const { data, response } = await call
  if (!response.ok || data === undefined) throw new Error(`HTTP ${response.status}`)
  return data
}
