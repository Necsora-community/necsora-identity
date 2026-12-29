import { afterEach, expect, it, vi } from 'vitest'

import { isAdmin } from './admin'

const tokenWith = (scope: string) => () => Promise.resolve(`x.${btoa(JSON.stringify({ scope }))}.x`)
const groups = (items: object[]) => vi.stubGlobal('fetch', async () => Response.json({ items, nextCursor: null }))

afterEach(() => vi.unstubAllGlobals())

it('is an administrator with the admin scope of identity', async () => {
  groups([])
  expect(await isAdmin(tokenWith('necsora-identity:read necsora-identity:admin'), 'u1')).toBe(true)
})

it('is an administrator as a member of the admin group of identity', async () => {
  groups([{ name: 'admin', module: 'necsora-identity' }])
  expect(await isAdmin(tokenWith('necsora-identity:read'), 'u1')).toBe(true)
})

it('is not an administrator otherwise', async () => {
  groups([
    { name: 'users', module: 'necsora-identity' },
    { name: 'admin', module: 'other' },
  ])
  expect(await isAdmin(tokenWith('necsora-identity:read'), 'u1')).toBe(false)
  expect(await isAdmin(tokenWith('necsora-identity:read'), null)).toBe(false)
})
