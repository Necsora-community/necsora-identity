// @vitest-environment node
import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

import { clerkHost, finalizeHeaders } from './finalize-headers.mjs'

const template = readFileSync(new URL('../public/_headers', import.meta.url), 'utf8')
// Chiave finta costruita al volo: nessuna chiave vera nel repository.
const HOST = 'example-1.clerk.accounts.dev'
const KEY = `pk_test_${Buffer.from(`${HOST}$`).toString('base64')}`
const csp = (content) => content.match(/Content-Security-Policy: (.*)/)[1]
const directive = (policy, name) => policy.split('; ').find((d) => d.startsWith(`${name} `))

describe('finalize-headers', () => {
  it('senza Clerk la CSP resta stretta', () => {
    const policy = csp(finalizeHeaders(template, { apiUrl: 'https://api.example.com/v1' }).content)
    expect(policy).not.toMatch(/clerk|cloudflare|unsafe/)
    expect(policy).not.toContain('__')
    expect(directive(policy, 'script-src')).toBe("script-src 'self'")
    expect(directive(policy, 'style-src')).toBe("style-src 'self'")
    expect(directive(policy, 'connect-src')).toBe("connect-src 'self' https://api.example.com")
  })

  it("con Clerk ammette solo le origini di Clerk e 'unsafe-inline' per i soli stili", () => {
    const policy = csp(finalizeHeaders(template, { apiUrl: '/api', clerkKey: KEY }).content)
    expect(policy).not.toContain('__')
    expect(directive(policy, 'script-src')).toBe(
      `script-src 'self' https://${HOST} https://challenges.cloudflare.com https://*.protect.clerk.com`,
    )
    expect(directive(policy, 'style-src')).toBe("style-src 'self' 'unsafe-inline'")
    expect(directive(policy, 'connect-src')).toBe(
      `connect-src 'self' https://${HOST} https://*.protect.clerk.com:*`,
    )
    expect(directive(policy, 'img-src')).toBe("img-src 'self' data: https://img.clerk.com")
    expect(directive(policy, 'frame-src')).toContain('https://challenges.cloudflare.com')
    expect(directive(policy, 'worker-src')).toBe("worker-src 'self' blob:")
    // Il resto resta chiuso, e gli script non hanno mai 'unsafe-inline' né 'unsafe-eval'.
    expect(directive(policy, 'script-src')).not.toContain('unsafe')
    expect(policy).toContain("default-src 'self'")
    expect(policy).toContain("frame-ancestors 'none'")
    expect(policy).toContain("object-src 'none'")
  })

  it('in staging aggiunge noindex', () => {
    expect(finalizeHeaders(template, { staging: true }).content).toContain('X-Robots-Tag: noindex')
  })

  it('rifiuta una chiave non valida', () => {
    expect(() => clerkHost('pk_test_!!!')).toThrow()
    expect(() => clerkHost(`sk_test_${Buffer.from(`${HOST}$`).toString('base64')}`)).toThrow()
    expect(() => finalizeHeaders(template, { clerkKey: 'non-una-chiave' })).toThrow()
    expect(clerkHost(KEY)).toBe(HOST)
  })
})
