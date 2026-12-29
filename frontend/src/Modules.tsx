import { useCallback, useState } from 'react'

import { tenantId, unwrap, type Api } from './api/client'
import { useI18n } from './i18n'
import { useList } from './useList'

// The modules this application can install in a tenant.
const AVAILABLE = ['necsora-identity', 'necsora-b2c-template-core']

// The library the components of this application are built with: part of them, so there is nothing
// to install. Keep the version equal to the one in their pyproject.toml.
const CORE = { name: 'necsora-core', version: '0.8.1' }

type Installed = { name: string; version: string }

export default function Modules({ api }: { api: Api }) {
  const { t } = useI18n()
  const [saveFailed, setSaveFailed] = useState(false)
  const load = useCallback(async () => {
    const data = await unwrap(api.register.GET('/v1/tenants/{tenantId}/modules', { params: { path: { tenantId } } }))
    return data as { items: Installed[] }
  }, [api])
  const { items, failed, reload } = useList(load)

  async function save(call: () => Promise<{ response: Response }>) {
    try {
      const { response } = await call()
      setSaveFailed(!response.ok)
    } catch {
      setSaveFailed(true)
    }
    reload()
  }

  const path = (name: string) => ({ params: { path: { tenantId, name } } })

  return (
    <>
      {(failed || saveFailed) && (
        <p role="alert" className="error">
          {t(saveFailed ? 'error.save' : 'error.load')}
        </p>
      )}
      <ul className="list">
        <li className="entry">
          <span>
            <strong>{CORE.name}</strong>
            <span className="muted">
              {t('modules.library')} {CORE.version}
            </span>
          </span>
        </li>
        {AVAILABLE.map((name) => {
          const installed = items.find((m) => m.name === name)
          return (
            <li key={name} className="entry">
              <span>
                <strong>{name}</strong>
                <span className="muted">
                  {installed ? `${t('modules.installed')} ${installed.version}` : t('modules.absent')}
                </span>
              </span>
              <span className="entry-actions">
                <button
                  className="ghost"
                  onClick={() => void save(() => api.register.PUT('/v1/tenants/{tenantId}/modules/{name}', path(name)))}
                >
                  {t(installed ? 'modules.upgrade' : 'modules.install')}
                </button>
                {installed && (
                  <button
                    className="ghost"
                    onClick={() =>
                      void save(() => api.register.DELETE('/v1/tenants/{tenantId}/modules/{name}', path(name)))
                    }
                  >
                    {t('modules.uninstall')}
                  </button>
                )}
              </span>
            </li>
          )
        })}
      </ul>
    </>
  )
}
