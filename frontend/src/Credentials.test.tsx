import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'

import Credentials from './Credentials'

const address = {
  id: 'e2',
  emailAddress: 'new@example.com',
  verification: { status: null as string | null },
  prepareVerification: vi.fn(async () => undefined),
  attemptVerification: vi.fn(async () => ({ id: 'e2', verification: { status: 'verified' } })),
}
const user = {
  passwordEnabled: true,
  primaryEmailAddress: { emailAddress: 'ada@example.com' },
  emailAddresses: [] as (typeof address)[],
  createEmailAddress: vi.fn(async () => address),
  update: vi.fn(async () => undefined),
  updatePassword: vi.fn(async () => undefined),
}

vi.mock('@clerk/react', () => ({
  useUser: () => ({ user }),
  useReverification: (action: unknown) => action,
}))

const type = (label: string, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } })

beforeEach(() => vi.clearAllMocks())
afterEach(cleanup)

it('changes the email after the code', async () => {
  render(<Credentials />)
  type('Nuova email', 'new@example.com')
  fireEvent.click(screen.getByRole('button', { name: 'Invia codice' }))
  await screen.findByLabelText('Codice di verifica')
  type('Codice di verifica', '123456')
  fireEvent.click(screen.getByRole('button', { name: 'Conferma' }))

  expect(await screen.findByText('Email aggiornata.')).toBeTruthy()
  expect(user.update).toHaveBeenCalledWith({ primaryEmailAddressId: 'e2' })
})

it('changes the password only when the two new ones match', async () => {
  render(<Credentials />)
  type('Password attuale', 'old-password')
  type('Nuova password', 'a-new-password')
  type('Ripeti la nuova password', 'another-one')
  fireEvent.click(screen.getByRole('button', { name: 'Cambia password' }))
  expect(screen.getByRole('alert').textContent).toBe('Le due password non coincidono.')
  expect(user.updatePassword).not.toHaveBeenCalled()

  type('Ripeti la nuova password', 'a-new-password')
  fireEvent.click(screen.getByRole('button', { name: 'Cambia password' }))
  expect(await screen.findByText('Password aggiornata.')).toBeTruthy()
  expect(user.updatePassword).toHaveBeenCalledWith({
    newPassword: 'a-new-password',
    currentPassword: 'old-password',
    signOutOfOtherSessions: true,
  })
})
