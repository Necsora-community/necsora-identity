import { useCallback, useState, type FormEvent } from 'react'

import { tenantId, unwrap, type Api } from './api/client'
import { useI18n } from './i18n'
import { useList } from './useList'

// Agents that act in the application tenant, each with an accountable user and fixed scopes.
export default function Agents({ api }: { api: Api }) {
  const { t } = useI18n()
  const [name, setName] = useState('')
  const [owner, setOwner] = useState('')
  const [scopes, setScopes] = useState('')
  const [saveFailed, setSaveFailed] = useState(false)
  const loadAgents = useCallback(
    () => unwrap(api.identity.GET('/v1/tenants/{tenantId}/agent-clients', { params: { path: { tenantId } } })),
    [api],
  )
  const loadUsers = useCallback(
    () => unwrap(api.identity.GET('/v1/tenants/{tenantId}/users', { params: { path: { tenantId } } })),
    [api],
  )
  const agents = useList(loadAgents)
  const users = useList(loadUsers)
  const active = users.items.filter((u) => u.status === 'active')

  async function save(call: () => Promise<unknown>) {
    try {
      await call()
      setSaveFailed(false)
    } catch {
      setSaveFailed(true)
    }
    agents.reload()
  }

  function add(event: FormEvent) {
    event.preventDefault()
    void save(async () => {
      await unwrap(
        api.identity.POST('/v1/tenants/{tenantId}/agent-clients', {
          params: { path: { tenantId } },
          body: { name: name.trim(), ownerUserId: owner, scopes: scopes.split(/[\s,]+/).filter(Boolean) },
        }),
      )
      setName('')
      setScopes('')
    })
  }

  return (
    <>
      <form className="fields" onSubmit={add}>
        <label>
          {t('agents.name')}
          <input required value={name} maxLength={100} onChange={(e) => setName(e.target.value)} />
        </label>
        <label>
          {t('agents.owner')}
          <select required value={owner} onChange={(e) => setOwner(e.target.value)}>
            <option value="">{t('agents.chooseOwner')}</option>
            {active.map((u) => (
              <option key={u.id} value={u.id}>
                {u.displayName}
              </option>
            ))}
          </select>
        </label>
        <label>
          {t('agents.scopes')}
          <input required value={scopes} placeholder="necsora-identity:read" onChange={(e) => setScopes(e.target.value)} />
        </label>
        <button type="submit">{t('form.add')}</button>
      </form>
      {(agents.failed || users.failed || saveFailed) && (
        <p role="alert" className="error">
          {t(saveFailed ? 'error.save' : 'error.load')}
        </p>
      )}
      {agents.items.length === 0 ? (
        <p className="muted">{t('list.empty')}</p>
      ) : (
        <ul className="list">
          {agents.items.map((agent) => (
            <li key={agent.id} className="entry">
              <span>
                <strong>{agent.name}</strong>
                <span className="muted">{agent.scopes.join(', ')}</span>
              </span>
              {agent.status === 'active' ? (
                <button
                  className="ghost"
                  onClick={() =>
                    void save(() =>
                      unwrap(
                        api.identity.POST('/v1/tenants/{tenantId}/agent-clients/{agent_client_id}/revocation', {
                          params: { path: { tenantId, agent_client_id: agent.id } },
                        }),
                      ),
                    )
                  }
                >
                  {t('agents.revoke')}
                </button>
              ) : (
                <span className="muted">{t('agents.revoked')}</span>
              )}
            </li>
          ))}
        </ul>
      )}
    </>
  )
}
