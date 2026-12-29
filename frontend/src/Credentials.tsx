import { useReverification, useUser } from '@clerk/react'
import { useState, type FormEvent } from 'react'

import { useI18n, type MessageKey } from './i18n'

type ClerkUser = NonNullable<ReturnType<typeof useUser>['user']>
type Address = ClerkUser['emailAddresses'][number]

const errorCode = (err: unknown) => (err as { errors?: { code?: string }[] } | null)?.errors?.[0]?.code

// Email and password of who signed in. Clerk keeps both, and asks to confirm the identity again
// (useReverification) when the last check is not recent. Only rendered with sign-in on.
export default function Credentials() {
  const { user } = useUser()
  if (!user) return null
  return (
    <>
      <Email user={user} />
      <Password user={user} />
    </>
  )
}

// The new address gets a code and, once verified, becomes the main one. The old one stays on the
// Clerk account: necsora-identity keeps the email of the first sign-in, and clerk-sync finds the
// account by it to ban a deactivated user.
function Email({ user }: { user: ClerkUser }) {
  const { t } = useI18n()
  const [email, setEmail] = useState('')
  const [code, setCode] = useState('')
  const [pending, setPending] = useState<Address | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<MessageKey | null>(null)
  const [done, setDone] = useState(false)
  const createAddress = useReverification((value: string) => user.createEmailAddress({ email: value }))
  const makePrimary = useReverification((id: string) => user.update({ primaryEmailAddressId: id }))

  async function run(action: () => Promise<void>) {
    setError(null)
    setDone(false)
    setBusy(true)
    try {
      await action()
    } catch (err) {
      const known = errorCode(err)
      setError(
        known === 'form_identifier_exists'
          ? 'email.error.taken'
          : known === 'form_code_incorrect'
            ? 'email.error.code'
            : 'email.error.generic',
      )
    }
    setBusy(false)
  }

  async function finish(address: Address) {
    await makePrimary(address.id)
    setPending(null)
    setEmail('')
    setDone(true)
  }

  function sendCode(event: FormEvent) {
    event.preventDefault()
    void run(async () => {
      const value = email.trim()
      // an address left on the account by an earlier change or attempt is used again
      const known = user.emailAddresses.find((a) => a.emailAddress.toLowerCase() === value.toLowerCase())
      if (known?.verification.status === 'verified') return finish(known)
      const address = known ?? (await createAddress(value))
      if (!address) return
      await address.prepareVerification({ strategy: 'email_code' })
      setCode('')
      setPending(address)
    })
  }

  function confirm(event: FormEvent) {
    event.preventDefault()
    if (!pending) return
    void run(async () => {
      const checked = await pending.attemptVerification({ code: code.trim() })
      if (checked.verification.status !== 'verified') return setError('email.error.code')
      await finish(checked)
    })
  }

  return (
    <section className="account-card">
      <h2>{t('email.title')}</h2>
      <p>
        <strong>{user.primaryEmailAddress?.emailAddress}</strong>
      </p>
      {pending ? (
        <form className="stack" onSubmit={confirm}>
          <p className="muted">
            {t('email.codeSent')} {pending.emailAddress}
          </p>
          <label>
            {t('email.code')}
            <input required inputMode="numeric" autoComplete="one-time-code" value={code} onChange={(e) => setCode(e.target.value)} />
          </label>
          <div className="row">
            <button type="submit" disabled={busy}>
              {t('email.confirm')}
            </button>
            <button type="button" className="ghost" onClick={() => setPending(null)}>
              {t('form.cancel')}
            </button>
          </div>
        </form>
      ) : (
        <form className="stack" onSubmit={sendCode}>
          <label>
            {t('email.new')}
            <input required type="email" maxLength={320} value={email} onChange={(e) => setEmail(e.target.value)} />
          </label>
          <div className="row">
            <button type="submit" disabled={busy}>
              {t('email.sendCode')}
            </button>
          </div>
        </form>
      )}
      {done && <p role="status">{t('email.done')}</p>}
      {error && (
        <p role="alert" className="error">
          {t(error)}
        </p>
      )}
    </section>
  )
}

const PASSWORD_ERRORS: Record<string, MessageKey> = {
  form_password_incorrect: 'password.error.current',
  form_password_validation_failed: 'password.error.current',
  form_password_pwned: 'password.error.weak',
  form_password_length_too_short: 'password.error.weak',
  form_password_not_strong_enough: 'password.error.weak',
}

// Accounts created by clerk-sync, or signed up with a code, have no password yet: they set one.
function Password({ user }: { user: ClerkUser }) {
  const { t } = useI18n()
  const [current, setCurrent] = useState('')
  const [next, setNext] = useState('')
  const [repeat, setRepeat] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<MessageKey | null>(null)
  const [done, setDone] = useState(false)
  const update = useReverification((currentPassword: string, newPassword: string) =>
    user.updatePassword({
      newPassword,
      currentPassword: currentPassword || undefined,
      signOutOfOtherSessions: true,
    }),
  )

  async function save(event: FormEvent) {
    event.preventDefault()
    setDone(false)
    if (next !== repeat) return setError('password.error.match')
    setError(null)
    setBusy(true)
    try {
      await update(current, next)
      setCurrent('')
      setNext('')
      setRepeat('')
      setDone(true)
    } catch (err) {
      setError(PASSWORD_ERRORS[errorCode(err) ?? ''] ?? 'password.error.generic')
    }
    setBusy(false)
  }

  return (
    <section className="account-card">
      <h2>{t('password.title')}</h2>
      <form className="stack" onSubmit={save}>
        {user.passwordEnabled && (
          <label>
            {t('password.current')}
            <input required type="password" autoComplete="current-password" value={current} onChange={(e) => setCurrent(e.target.value)} />
          </label>
        )}
        <label>
          {t('password.new')}
          <input required type="password" autoComplete="new-password" minLength={8} value={next} onChange={(e) => setNext(e.target.value)} />
        </label>
        <label>
          {t('password.repeat')}
          <input required type="password" autoComplete="new-password" value={repeat} onChange={(e) => setRepeat(e.target.value)} />
        </label>
        <div className="row">
          <button type="submit" disabled={busy}>
            {t('password.save')}
          </button>
        </div>
      </form>
      {done && <p role="status">{t('password.done')}</p>}
      {error && (
        <p role="alert" className="error">
          {t(error)}
        </p>
      )}
    </section>
  )
}
