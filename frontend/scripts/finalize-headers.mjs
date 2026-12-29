// Dopo la build: completa dist/_headers per l'ambiente di destinazione.
// Uso: node scripts/finalize-headers.mjs <file> <NOME_VARIABILE> [valore_di_default]
//
// - Inserisce nella CSP l'origine del backend letta da <NOME_VARIABILE>.
//   Se manca o è un percorso relativo (es. "/api"), basta 'self'.
// - Con VITE_CLERK_PUBLISHABLE_KEY aggiunge alla CSP solo ciò che serve ai componenti di Clerk
//   compreso 'unsafe-inline' per gli STILI (mai per gli script).
//   Senza la chiave la CSP resta quella stretta.
// - Con DEPLOY_ENV=staging aggiunge "X-Robots-Tag: noindex" a tutte le pagine,
//   così l'ambiente di test non finisce sui motori di ricerca.
import { readFileSync, writeFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'

/** Host dell'istanza Clerk, scritto (in base64) nella chiave pubblicabile: pk_test_<base64(host$)>. */
export function clerkHost(key) {
  const match = /^pk_(?:test|live)_([A-Za-z0-9+/=_-]+)$/.exec(key)
  const host = match ? Buffer.from(match[1], 'base64').toString('utf8') : ''
  if (!/^[a-z0-9.-]+\$$/.test(host)) throw new Error('VITE_CLERK_PUBLISHABLE_KEY non valida')
  return host.slice(0, -1)
}

export function finalizeHeaders(content, { apiUrl = '', clerkKey = '', staging = false } = {}) {
  const origin = apiUrl && !apiUrl.startsWith('/') ? new URL(apiUrl).origin : ''
  if (!content.includes('__API_ORIGIN__')) throw new Error('segnaposto __API_ORIGIN__ non trovato')
  content = content.replaceAll(' __API_ORIGIN__', origin ? ` ${origin}` : '')

  const host = clerkKey ? `https://${clerkHost(clerkKey)}` : ''
  const clerk = {
    __CLERK_SCRIPT__: `${host} https://challenges.cloudflare.com https://*.protect.clerk.com`,
    __CLERK_STYLE__: `'unsafe-inline'`,
    __CLERK_IMG__: 'https://img.clerk.com',
    __CLERK_CONNECT__: `${host} https://*.protect.clerk.com:*`,
  }
  for (const [placeholder, value] of Object.entries(clerk)) {
    if (!content.includes(placeholder)) throw new Error(`segnaposto ${placeholder} non trovato`)
    content = content.replaceAll(` ${placeholder}`, clerkKey ? ` ${value}` : '')
  }
  if (!content.includes('__CLERK_DIRECTIVES__')) throw new Error('segnaposto __CLERK_DIRECTIVES__ non trovato')
  content = content.replaceAll(
    '__CLERK_DIRECTIVES__',
    clerkKey ? `; frame-src https://challenges.cloudflare.com https://*.protect.clerk.com; worker-src 'self' blob:` : '',
  )

  if (staging) content = content.replace(/^\/\*$/m, '/*\n  X-Robots-Tag: noindex')
  return { content, origin, clerk: host }
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const [, , file, envName, fallback = ''] = process.argv
  const staging = process.env.DEPLOY_ENV === 'staging'
  try {
    const out = finalizeHeaders(readFileSync(file, 'utf8'), {
      apiUrl: process.env[envName] || fallback,
      clerkKey: process.env.VITE_CLERK_PUBLISHABLE_KEY || '',
      staging,
    })
    writeFileSync(file, out.content)
    console.log(
      `${file}: connect-src backend = ${out.origin || "'self'"} · Clerk = ${out.clerk || 'no'}${staging ? ' · staging: noindex' : ''}`,
    )
  } catch (e) {
    console.error(`${file}: ${e.message}`)
    process.exit(1)
  }
}
