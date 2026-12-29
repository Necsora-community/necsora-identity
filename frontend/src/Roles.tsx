import { useCallback, useState, type FormEvent } from 'react'

import { tenantId, unwrap, type Api } from './api/client'
import type { components } from './api/identity'
import { useI18n } from './i18n'
import { useList } from './useList'

type Role = components['schemas']['RoleOut']

// One role for each scope: clerk-sync gives the scope to the users the role is assigned to.
const SCOPE_ROLES = [
  'necsora-identity:read',
  'necsora-identity:admin',
  'necsora-b2c-template:read',
  'necsora-b2c-template:write',
  'necsora-b2c-template-core:read',
  'necsora-b2c-template-core:write',
]

// The roles of the tenant, after creating the scope roles that are missing.
async function loadRoles(api: Api) {
  const list = () =>
    unwrap(
      api.identity.GET('/v1/tenants/{tenantId}/roles', {
        params: { path: { tenantId }, query: { limit: 200 } },
      }),
    )
  const found = await list()
  const names = new Set(found.items.map((role) => role.name))
  const missing = SCOPE_ROLES.filter((name) => !names.has(name))
  if (missing.length === 0 || found.nextCursor) return found
  for (const name of missing) {
    await api.identity.POST('/v1/tenants/{tenantId}/roles', {
      params: { path: { tenantId } },
      body: { name },
    })
  }
  return list()
}

// Roles of the application tenant and who holds them. Kept by necsora-identity.
export default function Roles({ api, onChange }: { api: Api; onChange: () => void }) {
  const { t } = useI18n()
  const [name, setName] = useState('')
  const [open, setOpen] = useState<string | null>(null)
  const [saveFailed, setSaveFailed] = useState(false)
  const load = useCallback(() => loadRoles(api), [api])
  const roles = useList(load)

  async function save(call: () => Promise<{ response: Response }>) {
    try {
      const { response } = await call()
      setSaveFailed(!response.ok)
      return response.ok
    } catch {
      setSaveFailed(true)
      return false
    } finally {
      roles.reload()
      onChange()
    }
  }

  async function add(event: FormEvent) {
    event.preventDefault()
    const saved = await save(() =>
      api.identity.POST('/v1/tenants/{tenantId}/roles', {
        params: { path: { tenantId } },
        body: { name: name.trim() },
      }),
    )
    if (saved) setName('')
  }

  return (
    <>
      <p className="muted">{t('roles.hint')}</p>
      <form className="fields" onSubmit={add}>
        <label>
          {t('roles.name')}
          <input required value={name} maxLength={100} onChange={(e) => setName(e.target.value)} />
        </label>
        <button type="submit">{t('form.add')}</button>
      </form>
      {(roles.failed || saveFailed) && (
        <p role="alert" className="error">
          {t(saveFailed ? 'error.save' : 'error.load')}
        </p>
      )}
      {roles.items.length === 0 ? (
        <p className="muted">{t('list.empty')}</p>
      ) : (
        <ul className="list">
          {roles.items.map((role: Role) => (
            <li key={role.id}>
              <div className="group-head">
                <span>
                  <strong>{role.name}</strong>
                  <span className="muted">{role.module}</span>
                </span>
                <span className="entry-actions">
                  <button
                    className="ghost"
                    aria-expanded={open === role.id}
                    onClick={() => setOpen(open === role.id ? null : role.id)}
                  >
                    {t('roles.holders')}
                  </button>
                  {!role.predefined && (
                    <button
                      className="ghost"
                      onClick={() =>
                        void save(() =>
                          api.identity.DELETE('/v1/tenants/{tenantId}/roles/{role_id}', {
                            params: { path: { tenantId, role_id: role.id } },
                          }),
                        )
                      }
                    >
                      {t('roles.delete')}
                    </button>
                  )}
                </span>
              </div>
              {open === role.id && <Holders api={api} roleId={role.id} onChange={onChange} />}
            </li>
          ))}
        </ul>
      )}
    </>
  )
}

function Holders({ api, roleId, onChange }: { api: Api; roleId: string; onChange: () => void }) {
  const { t } = useI18n()
  const [saveFailed, setSaveFailed] = useState(false)
  const loadAssignments = useCallback(
    () =>
      unwrap(
        api.identity.GET('/v1/tenants/{tenantId}/roles/{role_id}/assignments', {
          params: { path: { tenantId, role_id: roleId } },
        }),
      ),
    [api, roleId],
  )
  const loadUsers = useCallback(
    () => unwrap(api.identity.GET('/v1/tenants/{tenantId}/users', { params: { path: { tenantId } } })),
    [api],
  )
  const loadGroups = useCallback(
    () => unwrap(api.identity.GET('/v1/tenants/{tenantId}/groups', { params: { path: { tenantId } } })),
    [api],
  )
  const assignments = useList(loadAssignments)
  const users = useList(loadUsers)
  const groups = useList(loadGroups)

  const path = (subject: string) => ({ params: { path: { tenantId, role_id: roleId, subject_id: subject } } })

  async function save(call: () => Promise<{ response: Response }>) {
    try {
      const { response } = await call()
      setSaveFailed(!response.ok)
    } catch {
      setSaveFailed(true)
    }
    assignments.reload()
    onChange()
  }

  const subjects = [
    ...users.items.filter((u) => u.status === 'active').map((u) => ({ id: u.id, name: u.displayName })),
    ...groups.items.map((g) => ({ id: g.id, name: `${t('profiles.group')} ${g.name}` })),
  ]
  const nameOf = (id: string) => subjects.find((s) => s.id === id)?.name ?? id
  const assigned = new Set(assignments.items.map((a) => a.subjectId))

  return (
    <div className="group-members">
      {(assignments.failed || users.failed || groups.failed || saveFailed) && (
        <p role="alert" className="error">
          {t(saveFailed ? 'error.save' : 'error.load')}
        </p>
      )}
      <ul className="list">
        {assignments.items.map((a) => (
          <li key={a.subjectId} className="entry">
            <strong>{nameOf(a.subjectId)}</strong>
            <button
              className="ghost"
              onClick={() =>
                void save(() =>
                  api.identity.DELETE('/v1/tenants/{tenantId}/roles/{role_id}/assignments/{subject_id}', path(a.subjectId)),
                )
              }
            >
              {t('groups.remove')}
            </button>
          </li>
        ))}
      </ul>
      <label>
        {t('profiles.assign')}
        <select
          value=""
          onChange={(e) => {
            const subject = e.target.value
            void save(() =>
              api.identity.PUT('/v1/tenants/{tenantId}/roles/{role_id}/assignments/{subject_id}', path(subject)),
            )
          }}
        >
          <option value="">{t('profiles.choose')}</option>
          {subjects
            .filter((s) => !assigned.has(s.id))
            .map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
        </select>
      </label>
    </div>
  )
}
