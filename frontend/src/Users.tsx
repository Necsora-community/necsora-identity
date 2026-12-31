import { useCallback, useState, type FormEvent } from 'react'

import { tenantId, unwrap, type Api, type User } from './api/client'
import { useI18n } from './i18n'
import { useList } from './useList'

// Users of the application tenant, kept by necsora-identity. What they may do comes from their groups.
export default function Users({ api }: { api: Api }) {
  const { t } = useI18n()
  const [email, setEmail] = useState('')
  const [name, setName] = useState('')
  const [saveFailed, setSaveFailed] = useState(false)
  const load = useCallback(
    () => unwrap(api.identity.GET('/v1/tenants/{tenantId}/users', { params: { path: { tenantId } } })),
    [api],
  )
  const { items, failed, reload } = useList(load)

  async function save(call: () => Promise<unknown>) {
    try {
      await call()
      setSaveFailed(false)
    } catch {
      setSaveFailed(true)
    }
    reload()
  }

  function add(event: FormEvent) {
    event.preventDefault()
    void save(async () => {
      await unwrap(
        api.identity.POST('/v1/tenants/{tenantId}/users', {
          params: { path: { tenantId } },
          body: { email: email.trim(), displayName: name.trim() },
        }),
      )
      setEmail('')
      setName('')
    })
  }

  const path = (user: User) => ({ params: { path: { tenantId, user_id: user.id } } })

  return (
    <>
      <form className="fields" onSubmit={add}>
        <label>
          {t('users.name')}
          <input required value={name} maxLength={200} onChange={(e) => setName(e.target.value)} />
        </label>
        <label>
          {t('users.email')}
          <input required type="email" value={email} maxLength={320} onChange={(e) => setEmail(e.target.value)} />
        </label>
        <button type="submit">{t('form.add')}</button>
      </form>
      {(failed || saveFailed) && (
        <p role="alert" className="error">
          {t(saveFailed ? 'error.save' : 'error.load')}
        </p>
      )}
      {items.length === 0 ? (
        <p className="muted">{t('list.empty')}</p>
      ) : (
        <ul className="list">
          {items.map((user) => (
            <li key={user.id} className="entry">
              <span>
                <strong>{user.displayName}</strong>
                <span className="muted">{user.email}</span>
              </span>
              {user.status === 'active' ? (
                <span className="entry-actions">
                  <button
                    className="ghost"
                    onClick={() =>
                      void save(() =>
                        unwrap(api.identity.POST('/v1/tenants/{tenantId}/users/{user_id}/deactivation', path(user))),
                      )
                    }
                  >
                    {t('users.deactivate')}
                  </button>
                </span>
              ) : (
                <span className="entry-actions">
                  <span className="muted">{t('users.deactivated')}</span>
                  <button
                    className="ghost"
                    onClick={() =>
                      void save(() =>
                        unwrap(api.identity.POST('/v1/tenants/{tenantId}/users/{user_id}/reactivation', path(user))),
                      )
                    }
                  >
                    {t('users.reactivate')}
                  </button>
                </span>
              )}
            </li>
          ))}
        </ul>
      )}
    </>
  )
}
