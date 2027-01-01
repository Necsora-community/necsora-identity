// What depends on the installation. necsora-identity, when it serves the frontend, sets it at run
// time in /config.js; elsewhere it comes from the VITE_* variables of the build.
type Config = {
  apiUrl?: string
  identityRoute?: string
  clerkPublishableKey?: string
  clerkJwtTemplate?: string
  tenantId?: string
  scopeRoles?: string
  /** Top bar with Admin, notifications and photo only: no app name, other components or menu items. */
  adminOnly?: boolean
}

const served = (globalThis as { necsoraConfig?: Config }).necsoraConfig

export const config: Config = served ?? {
  apiUrl: import.meta.env.VITE_API_URL,
  clerkPublishableKey: import.meta.env.VITE_CLERK_PUBLISHABLE_KEY,
  clerkJwtTemplate: import.meta.env.VITE_CLERK_JWT_TEMPLATE,
  tenantId: import.meta.env.VITE_TENANT_ID,
  scopeRoles: import.meta.env.VITE_SCOPE_ROLES,
}
