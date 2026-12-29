import { useCallback, useState, type FormEvent } from 'react'

import { tenantId, unwrap, type Api } from './api/client'
import type { components } from './api/identity'
import { useI18n } from './i18n'
import { useList } from './useList'

type Profile = components['schemas']['ProfileOut']

// Profiles of the application tenant: sets of roles given to users and groups.
// Kept by necsora-identity.
export default function Profiles({ api }: { api: Api }) {
  const { t } = useI18n()
  const [name, setName] = useState('')
  const [open, setOpen] = useState<string | null>(null)
  const [saveFailed, setSaveFailed] = useState(false)
  const load = useCallback(
    () => unwrap(api.identity.GET('/v1/tenants/{tenantId}/profiles', { params: { path: { tenantId } } })),
    [api],
  )
  const profiles = useList(load)

  async function save(call: () => Promise<{ response: Response }>) {
    try {
      const { response } = await call()
      setSaveFailed(!response.ok)
      return response.ok
    } catch {
      setSaveFailed(true)
      return false
    } finally {
      profiles.reload()
    }
  }

  async function add(event: FormEvent) {
    event.preventDefault()
    const saved = await save(() =>
      api.identity.POST('/v1/tenants/{tenantId}/profiles', {
        params: { path: { tenantId } },
        body: { name: name.trim() },
      }),
    )
    if (saved) setName('')
  }

  return (
    <>
      <p className="muted">{t('profiles.hint')}</p>
      <form className="fields" onSubmit={add}>
        <label>
          {t('profiles.name')}
          <input required value={name} maxLength={100} onChange={(e) => setName(e.target.value)} />
        </label>
        <button type="submit">{t('form.add')}</button>
      </form>
      {(profiles.failed || saveFailed) && (
        <p role="alert" className="error">
          {t(saveFailed ? 'error.save' : 'error.load')}
        </p>
      )}
      {profiles.items.length === 0 ? (
        <p className="muted">{t('list.empty')}</p>
      ) : (
        <ul className="list">
          {profiles.items.map((profile: Profile) => (
            <li key={profile.id}>
              <div className="group-head">
                <span>
                  <strong>{profile.name}</strong>
                  <span className="muted">{profile.validFrom}</span>
                </span>
                <span className="entry-actions">
                  <button
                    className="ghost"
                    aria-expanded={open === profile.id}
                    onClick={() => setOpen(open === profile.id ? null : profile.id)}
                  >
                    {t('profiles.manage')}
                  </button>
                  <button
                    className="ghost"
                    onClick={() =>
                      void save(() =>
                        api.identity.DELETE('/v1/tenants/{tenantId}/profiles/{profile_id}', {
                          params: { path: { tenantId, profile_id: profile.id } },
                        }),
                      )
                    }
                  >
                    {t('profiles.delete')}
                  </button>
                </span>
              </div>
              {open === profile.id && <Details api={api} profile={profile} onRoles={profiles.reload} />}
            </li>
          ))}
        </ul>
      )}
    </>
  )
}

// Who has the profile, and which roles it holds.
function Details({ api, profile, onRoles }: { api: Api; profile: Profile; onRoles: () => void }) {
  const { t } = useI18n()
  const [saveFailed, setSaveFailed] = useState(false)
  const path = { tenantId, profile_id: profile.id }
  const loadAssignments = useCallback(
    () =>
      unwrap(
        api.identity.GET('/v1/tenants/{tenantId}/profiles/{profile_id}/assignments', {
          params: { path: { tenantId, profile_id: profile.id } },
        }),
      ),
    [api, profile.id],
  )
  const loadUsers = useCallback(
    () => unwrap(api.identity.GET('/v1/tenants/{tenantId}/users', { params: { path: { tenantId } } })),
    [api],
  )
  const loadGroups = useCallback(
    () => unwrap(api.identity.GET('/v1/tenants/{tenantId}/groups', { params: { path: { tenantId } } })),
    [api],
  )
  const loadRoles = useCallback(
    () => unwrap(api.identity.GET('/v1/tenants/{tenantId}/roles', { params: { path: { tenantId } } })),
    [api],
  )
  const assignments = useList(loadAssignments)
  const users = useList(loadUsers)
  const groups = useList(loadGroups)
  const roles = useList(loadRoles)

  async function save(call: () => Promise<{ response: Response }>) {
    try {
      const { response } = await call()
      setSaveFailed(!response.ok)
    } catch {
      setSaveFailed(true)
    }
    assignments.reload()
    onRoles()
  }

  const subjects = [
    ...users.items.filter((u) => u.status === 'active').map((u) => ({ id: u.id, name: u.displayName })),
    ...groups.items.map((g) => ({ id: g.id, name: `${t('profiles.group')} ${g.name}` })),
  ]
  const nameOf = (id: string) => subjects.find((s) => s.id === id)?.name ?? id
  const assigned = new Set(assignments.items.map((a) => a.subjectId))

  return (
    <div className="group-members">
      {(assignments.failed || users.failed || groups.failed || roles.failed || saveFailed) && (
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
                  api.identity.DELETE('/v1/tenants/{tenantId}/profiles/{profile_id}/assignments/{subject_id}', {
                    params: { path: { ...path, subject_id: a.subjectId } },
                  }),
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
              api.identity.PUT('/v1/tenants/{tenantId}/profiles/{profile_id}/assignments/{subject_id}', {
                params: { path: { ...path, subject_id: subject } },
              }),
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
      {roles.items.length === 0 ? (
        <p className="muted">{t('profiles.noRoles')}</p>
      ) : (
        <fieldset>
          <legend>{t('profiles.roles')}</legend>
          {roles.items.map((role) => (
            <label key={role.id}>
              <input
                type="checkbox"
                checked={profile.roleIds.includes(role.id)}
                onChange={(e) => {
                  const options = { params: { path: { ...path, role_id: role.id } } }
                  const url = '/v1/tenants/{tenantId}/profiles/{profile_id}/roles/{role_id}'
                  void save(() =>
                    e.target.checked ? api.identity.PUT(url, options) : api.identity.DELETE(url, options),
                  )
                }}
              />{' '}
              {role.name}
            </label>
          ))}
        </fieldset>
      )}
    </div>
  )
}
