/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Backend URL. Leave empty locally: the Vite proxy on /api is used. */
  readonly VITE_API_URL?: string
  /** Clerk publishable key (pk_test_… / pk_live_…). Without it the app runs with no sign-in. */
  readonly VITE_CLERK_PUBLISHABLE_KEY?: string
  /** Name of the Clerk JWT template used for the token sent to the backend. */
  readonly VITE_CLERK_JWT_TEMPLATE?: string
  /** Application tenant used in the API paths of a multi-tenant application. */
  readonly VITE_SCOPE_ROLES?: string
  readonly VITE_TENANT_ID?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
