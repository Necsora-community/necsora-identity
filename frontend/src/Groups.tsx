import { useCallback, useState, type FormEvent } from 'react'

import { tenantId, unwrap, type Api, type Group } from './api/client'
import { useI18n } from './i18n'
import { useList } from './useList'

// Groups of the application tenant and their members, kept by necsora-identity.
export default function Groups({ api, onChange }: { api: Api; onChange: () => void }) {
  const { t } = useI18n()
  const [name, setName] = useState('')
  const [open, setOpen] = useState<{ id: string; panel: 'members' | 'roles' } | null>(null)
  const [saveFailed, setSaveFailed] = useState(false)
  const loadRoles = useCallback(() => rolesWithHolders(api), [api])
  const roles = useList(loadRoles)
  const load = useCallback(
    () => unwrap(api.identity.GET('/v1/tenants/{tenantId}/groups', { params: { path: { tenantId } } })),
    [api],
  )
  const groups = useList(load)

  const isOpen = (id: string, panel: 'members' | 'roles') => open?.id === id && open.panel === panel
  const toggle = (id: string, panel: 'members' | 'roles') => setOpen(isOpen(id, panel) ? null : { id, panel })
  const rolesOf = (id: string) => roles.items.filter((r) => r.holders.includes(id)).map((r) => r.name)

  async function setRole(groupId: string, roleId: string, given: boolean) {
    const options = { params: { path: { tenantId, role_id: roleId, subject_id: groupId } } }
    const route = '/v1/tenants/{tenantId}/roles/{role_id}/assignments/{subject_id}'
    try {
      const { response } = given ? await api.identity.PUT(route, options) : await api.identity.DELETE(route, options)
      setSaveFailed(!response.ok)
    } catch {
      setSaveFailed(true)
    }
    roles.reload()
    onChange()
  }

  async function add(event: FormEvent) {
    event.preventDefault()
    try {
      await unwrap(
        api.identity.POST('/v1/tenants/{tenantId}/groups', {
          params: { path: { tenantId } },
          body: { name: name.trim() },
        }),
      )
      setName('')
      setSaveFailed(false)
    } catch {
      setSaveFailed(true)
    }
    groups.reload()
  }

  return (
    <>
      <p className="muted">{t('groups.hint')}</p>
      <form className="fields" onSubmit={add}>
        <label>
          {t('groups.name')}
          <input required value={name} maxLength={100} onChange={(e) => setName(e.target.value)} />
        </label>
        <button type="submit">{t('form.add')}</button>
      </form>
      {(groups.failed || roles.failed || saveFailed) && (
        <p role="alert" className="error">
          {t(saveFailed ? 'error.save' : 'error.load')}
        </p>
      )}
      {groups.items.length === 0 ? (
        <p className="muted">{t('list.empty')}</p>
      ) : (
        <ul className="list">
          {groups.items.map((group: Group) => (
            <li key={group.id}>
              <div className="group-head">
                <span>
                  <strong>{group.name}</strong>
                  <span className="muted">{group.module}</span>
                  <span className="muted">
                    {t('groups.roles')}: {rolesOf(group.id).join(', ') || t('groups.noRole')}
                  </span>
                </span>
                <span className="entry-actions">
                  <button
                    className="ghost"
                    aria-expanded={isOpen(group.id, 'members')}
                    onClick={() => toggle(group.id, 'members')}
                  >
                    {t('groups.members')}
                  </button>
                  <button
                    className="ghost"
                    aria-expanded={isOpen(group.id, 'roles')}
                    onClick={() => toggle(group.id, 'roles')}
                  >
                    {t('groups.roles')}
                  </button>
                </span>
              </div>
              {isOpen(group.id, 'members') && <Members api={api} groupId={group.id} />}
              {isOpen(group.id, 'roles') && (
                <div className="group-members">
                  {roles.items.length === 0 ? (
                    <p className="muted">{t('list.empty')}</p>
                  ) : (
                    <fieldset>
                      <legend>{t('groups.allRoles')}</legend>
                      {roles.items.map((role) => (
                        <label key={role.id}>
                          <input
                            type="checkbox"
                            checked={role.holders.includes(group.id)}
                            onChange={(e) => void setRole(group.id, role.id, e.target.checked)}
                          />{' '}
                          {role.name}
                        </label>
                      ))}
                    </fieldset>
                  )}
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
    </>
  )
}

function Members({ api, groupId }: { api: Api; groupId: string }) {
  const { t } = useI18n()
  const [saveFailed, setSaveFailed] = useState(false)
  const loadMembers = useCallback(
    () =>
      unwrap(
        api.identity.GET('/v1/tenants/{tenantId}/groups/{group_id}/members', {
          params: { path: { tenantId, group_id: groupId } },
        }),
      ),
    [api, groupId],
  )
  const loadUsers = useCallback(
    () => unwrap(api.identity.GET('/v1/tenants/{tenantId}/users', { params: { path: { tenantId } } })),
    [api],
  )
  const members = useList(loadMembers)
  const users = useList(loadUsers)

  const path = (member: string) => ({ params: { path: { tenantId, group_id: groupId, member_id: member } } })

  async function save(call: () => Promise<{ response: Response }>) {
    try {
      const { response } = await call()
      setSaveFailed(!response.ok)
    } catch {
      setSaveFailed(true)
    }
    members.reload()
  }

  const nameOf = (id: string) => users.items.find((u) => u.id === id)?.displayName ?? id
  const candidates = users.items.filter(
    (u) => u.status === 'active' && !members.items.some((m) => m.memberId === u.id && m.direct),
  )

  return (
    <div className="group-members">
      {(members.failed || users.failed || saveFailed) && (
        <p role="alert" className="error">
          {t(saveFailed ? 'error.save' : 'error.load')}
        </p>
      )}
      <ul className="list">
        {members.items.map((member) => (
          <li key={member.memberId} className="entry">
            <span>
              <strong>{nameOf(member.memberId)}</strong>
              {!member.direct && <span className="muted">{t('groups.inherited')}</span>}
            </span>
            {member.direct && (
              <button
                className="ghost"
                onClick={() =>
                  void save(() =>
                    api.identity.DELETE(
                      '/v1/tenants/{tenantId}/groups/{group_id}/members/{member_id}',
                      path(member.memberId),
                    ),
                  )
                }
              >
                {t('groups.remove')}
              </button>
            )}
          </li>
        ))}
      </ul>
      <label>
        {t('groups.addMember')}
        <select
          value=""
          onChange={(e) => {
            const member = e.target.value
            void save(() =>
              api.identity.PUT('/v1/tenants/{tenantId}/groups/{group_id}/members/{member_id}', path(member)),
            )
          }}
        >
          <option value="">{t('groups.chooseUser')}</option>
          {candidates.map((u) => (
            <option key={u.id} value={u.id}>
              {u.displayName}
            </option>
          ))}
        </select>
      </label>
    </div>
  )
}

/**
 * All the roles of the tenant, each with who holds it: identity lists the holders of a role, not the
 * roles of a group.
 */
async function rolesWithHolders(api: Api) {
  const { items } = await unwrap(
    api.identity.GET('/v1/tenants/{tenantId}/roles', { params: { path: { tenantId }, query: { limit: 200 } } }),
  )
  const holdersOf = async (roleId: string) => {
    const holders: string[] = []
    let cursor: string | undefined
    do {
      const page = await unwrap(
        api.identity.GET('/v1/tenants/{tenantId}/roles/{role_id}/assignments', {
          params: { path: { tenantId, role_id: roleId }, query: { limit: 200, cursor } },
        }),
      )
      holders.push(...page.items.map((a) => a.subjectId))
      cursor = page.nextCursor ?? undefined
    } while (cursor)
    return holders
  }
  return { items: await Promise.all(items.map(async (role) => ({ ...role, holders: await holdersOf(role.id) }))) }
}
