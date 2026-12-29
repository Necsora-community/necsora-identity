import { render, screen } from '@testing-library/react'
import { expect, test, vi } from 'vitest'

import type { Api } from './api/client'
import Roles from './Roles'

test('creates the scope roles that are missing', async () => {
  const items = [{ id: 'r1', name: 'necsora-identity:read', module: null, predefined: false }]
  const POST = vi.fn(async (_path: string, { body }: { body: { name: string } }) => {
    items.push({ id: body.name, name: body.name, module: null, predefined: false })
    return { response: new Response() }
  })
  const GET = vi.fn(async () => ({ data: { items: [...items] }, response: new Response() }))
  const api = { identity: { GET, POST } } as unknown as Api

  render(<Roles api={api} onChange={() => {}} />)

  expect(await screen.findByText('necsora-identity:admin')).toBeTruthy()
  expect(POST.mock.calls.map(([, options]) => options.body.name)).toEqual([
    'necsora-identity:admin',
  ])
})
