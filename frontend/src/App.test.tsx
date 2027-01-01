import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'

import App from './App'
import { config } from './config'

const users = [
  { id: 'u1', email: 'ada@example.com', displayName: 'Ada', status: 'active' },
]
const groups = [
  { id: 'g1', name: 'admin', module: 'necsora-identity', predefined: true },
  { id: 'g2', name: 'users', module: 'necsora-identity', predefined: true },
]
const profiles = [{ id: 'p1', name: 'Staff', validFrom: '2026-01-01', validTo: null, roleIds: [] }]
const roles = [{ id: 'r1', name: 'Sales', module: null, predefined: false, permissions: [] }]
const menuItems = [
  { id: 'm1', parentId: null, description: 'Listino', notes: null, url: '/listino', position: 0, roleIds: [], predefined: false },
]
const requests: Request[] = []

beforeEach(() => {
  requests.length = 0
  vi.stubGlobal('fetch', async (request: Request) => {
    requests.push(request.clone())
    if (request.method !== 'GET') return Response.json({ id: 'u2' }, { status: 201 })
    const path = new URL(request.url).pathname
    if (path.endsWith('/me/avatar')) return new Response(null, { status: 404 })
    const list = path.endsWith('/groups')
      ? groups
      : path.endsWith('/users')
        ? users
        : path.endsWith('/profiles')
          ? profiles
          : path.endsWith('/roles')
            ? roles
            : path.endsWith('/menu-items')
              ? menuItems
              : []
    return Response.json({ items: list, nextCursor: null })
  })
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

// The screens are in the submenu of "Admin"
function open(name: string) {
  fireEvent.click(screen.getByRole('button', { name: 'Admin' }))
  fireEvent.click(screen.getByRole('button', { name }))
}

it('opens the screen named in the address', async () => {
  window.location.hash = '#/admin/groups'
  render(<App />)
  expect(screen.getByRole('heading', { level: 1 }).textContent).toBe('Gruppi')
  fireEvent.click(screen.getByRole('button', { name: 'necsora-identity' }))
  expect(window.location.hash).toBe('')
  expect(screen.getByRole('heading', { level: 1 }).textContent).toBe('Home')
})

it('can show only the administration in the top bar', async () => {
  config.adminOnly = true
  render(<App />)
  expect(screen.getByRole('button', { name: 'Admin' })).toBeTruthy()
  expect(screen.queryByRole('button', { name: 'necsora-identity' })).toBeNull()
  expect(screen.getByRole('navigation').children).toHaveLength(1)
  // the settings open from the photo, the only button besides Admin and the notifications
  expect(screen.queryByRole('button', { name: 'Il mio profilo' })).toBeNull()
  fireEvent.click(screen.getByRole('button', { name: 'Impostazioni' }))
  fireEvent.click(screen.getByRole('button', { name: 'Il mio profilo' }))
  expect(screen.getByRole('heading', { level: 1 }).textContent).toBe('Il mio profilo')
  config.adminOnly = false
})

it('opens on an empty home page, reached again from the name of the app', async () => {
  const { container } = render(<App />)
  const empty = () => {
    expect(screen.getByRole('heading', { level: 1 }).textContent).toBe('Home')
    expect(container.querySelector('main')?.children).toHaveLength(1)
  }

  empty()
  open('Utenti')
  expect(await screen.findByText('ada@example.com')).toBeTruthy()
  fireEvent.click(container.querySelector('.app-name')!)
  empty()
})

it('lists the users and deactivates one', async () => {
  render(<App />)
  open('Utenti')

  expect(await screen.findByText('ada@example.com')).toBeTruthy()
  fireEvent.click(screen.getByRole('button', { name: 'Disattiva' }))

  await vi.waitFor(() =>
    expect(requests.map((r) => r.url)).toContainEqual(
      expect.stringContaining('/api/identity/v1/tenants/demo/users/u1/deactivation'),
    ),
  )
})

it('adds a user to a group', async () => {
  render(<App />)
  open('Gruppi')
  fireEvent.click((await screen.findAllByRole('button', { name: 'Membri' }))[0])

  await screen.findByRole('option', { name: 'Ada' })
  fireEvent.change(screen.getByLabelText('Aggiungi utente'), { target: { value: 'u1' } })

  await vi.waitFor(() =>
    expect(requests.filter((r) => r.method === 'PUT').map((r) => r.url)).toContainEqual(
      expect.stringContaining('/api/identity/v1/tenants/demo/groups/g1/members/u1'),
    ),
  )
})

it('assigns a profile to a user', async () => {
  render(<App />)
  open('Profili')
  fireEvent.click(await screen.findByRole('button', { name: 'Gestisci' }))

  await screen.findByRole('option', { name: 'Ada' })
  fireEvent.change(screen.getByLabelText('Assegna a'), { target: { value: 'u1' } })

  await vi.waitFor(() =>
    expect(requests.filter((r) => r.method === 'PUT').map((r) => r.url)).toContainEqual(
      expect.stringContaining('/api/identity/v1/tenants/demo/profiles/p1/assignments/u1'),
    ),
  )
})

it('opens the notifications and the profile photo page', async () => {
  render(<App />)

  fireEvent.click(screen.getByRole('button', { name: 'Notifiche' }))
  expect(screen.getByText('Nessuna notifica.')).toBeTruthy()

  fireEvent.click(screen.getByRole('button', { name: 'Il mio profilo' }))
  expect(screen.getByRole('button', { name: 'Carica foto' })).toBeTruthy()
  await vi.waitFor(() => expect(requests.map((r) => r.url)).toContainEqual(expect.stringContaining('/api/identity/v1/me/avatar')))
})

it('shows the saved photo in the top bar', async () => {
  const lists = globalThis.fetch
  vi.stubGlobal('fetch', async (request: Request) =>
    request.url.endsWith('/me/avatar')
      ? new Response('png', { headers: { 'Content-Type': 'image/png' } })
      : lists(request),
  )
  render(<App />)

  await vi.waitFor(() =>
    expect(screen.getByRole('button', { name: 'Il mio profilo' }).querySelector('img')?.src).toMatch(/^data:image\/png/),
  )
})

it('creates a menu item and gives it a role', async () => {
  render(<App />)
  // Without sign-in the whole menu is in the top bar
  expect(await screen.findByRole('link', { name: 'Listino' })).toBeTruthy()
  open('Menu')

  fireEvent.change(screen.getByLabelText('Descrizione'), { target: { value: 'Ordini' } })
  fireEvent.click(screen.getByRole('button', { name: 'Aggiungi' }))
  // The item, its role, and the role given to the item
  await vi.waitFor(() => expect(requests.filter((r) => r.method !== 'GET' && !r.url.endsWith('/me'))).toHaveLength(3))
  const [item, role, link] = requests.filter((r) => r.method !== 'GET')
  expect(await item.json()).toEqual({ description: 'Ordini', url: null, parentId: null })
  expect(await role.json()).toEqual({ name: 'menu:Ordini' })
  expect(link.url).toContain('/api/identity/v1/tenants/demo/menu-items/u2/roles/u2')

  fireEvent.click(await screen.findByRole('button', { name: 'Modifica' }))
  fireEvent.click(await screen.findByRole('checkbox', { name: 'Sales' }))
  await vi.waitFor(() =>
    expect(requests.filter((r) => r.method === 'PUT').map((r) => r.url)).toContainEqual(
      expect.stringContaining('/api/identity/v1/tenants/demo/menu-items/m1/roles/r1'),
    ),
  )
})

it('shows every role on a group and gives it one', async () => {
  render(<App />)
  open('Gruppi')
  expect(await screen.findAllByText('Ruoli: nessuno')).toHaveLength(2)
  fireEvent.click(screen.getAllByRole('button', { name: 'Ruoli' })[0])
  fireEvent.click(await screen.findByRole('checkbox', { name: 'Sales' }))

  await vi.waitFor(() =>
    expect(requests.filter((r) => r.method === 'PUT').map((r) => r.url)).toContainEqual(
      expect.stringContaining('/api/identity/v1/tenants/demo/roles/r1/assignments/g1'),
    ),
  )
})
