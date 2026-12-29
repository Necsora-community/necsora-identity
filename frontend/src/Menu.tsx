import { useCallback, useState, type FormEvent } from 'react'

import { tenantId, unwrap, type Api } from './api/client'
import type { components } from './api/identity'
import { useI18n } from './i18n'
import { useList } from './useList'

type Item = components['schemas']['MenuItemOut']
type Role = components['schemas']['RoleOut']

// The menu of the application tenant: a tree of items, each seen by the holders of its roles.
// Kept by necsora-identity.
export default function Menu({ api, onChange }: { api: Api; onChange: () => void }) {
  const { t } = useI18n()
  const [description, setDescription] = useState('')
  const [url, setUrl] = useState('')
  const [parentId, setParentId] = useState('')
  const [open, setOpen] = useState<string | null>(null)
  const [saveFailed, setSaveFailed] = useState(false)
  const loadItems = useCallback(
    () => unwrap(api.identity.GET('/v1/tenants/{tenantId}/menu-items', { params: { path: { tenantId } } })),
    [api],
  )
  const loadRoles = useCallback(
    () =>
      unwrap(
        api.identity.GET('/v1/tenants/{tenantId}/roles', {
          params: { path: { tenantId }, query: { limit: 200 } },
        }),
      ),
    [api],
  )
  const menu = useList(loadItems)
  const roles = useList(loadRoles)

  async function save(call: () => Promise<{ response: Response }>) {
    try {
      const { response } = await call()
      setSaveFailed(!response.ok)
      return response.ok
    } catch {
      setSaveFailed(true)
      return false
    } finally {
      menu.reload()
      onChange()
    }
  }

  // A new item comes with its own role: whoever holds it sees the item. If the role cannot be made
  // or given to the item, neither is kept.
  async function createWithRole(): Promise<{ response: Response; id?: string }> {
    const item = await api.identity.POST('/v1/tenants/{tenantId}/menu-items', {
      params: { path: { tenantId } },
      body: { description: description.trim(), url: url.trim() || null, parentId: parentId || null },
    })
    if (!item.data) return item
    const itemPath = { tenantId, menu_item_id: item.data.id }
    const dropItem = () =>
      api.identity.DELETE('/v1/tenants/{tenantId}/menu-items/{menu_item_id}', { params: { path: itemPath } })

    const role = await createRole(api, description.trim())
    if (!role.data) {
      await dropItem()
      return role
    }
    const link = await api.identity.PUT('/v1/tenants/{tenantId}/menu-items/{menu_item_id}/roles/{role_id}', {
      params: { path: { ...itemPath, role_id: role.data.id } },
    })
    if (!link.response.ok) {
      await dropItem()
      await api.identity.DELETE('/v1/tenants/{tenantId}/roles/{role_id}', {
        params: { path: { tenantId, role_id: role.data.id } },
      })
      return link
    }
    return { response: link.response, id: item.data.id }
  }

  async function add(event: FormEvent) {
    event.preventDefault()
    let created: string | undefined
    const saved = await save(async () => {
      const result = await createWithRole()
      created = result.id
      return result
    })
    roles.reload()
    if (!saved) return
    setDescription('')
    setUrl('')
    setOpen(created ?? null)
  }

  // The items come depth first, so the parent of each one is already counted
  const depths = new Map<string, number>()
  for (const item of menu.items) depths.set(item.id, item.parentId ? (depths.get(item.parentId) ?? 0) + 1 : 0)
  const indented = (item: Item) => `${'— '.repeat(depths.get(item.id) ?? 0)}${item.description}`
  const roleNames = (item: Item) =>
    item.roleIds.map((id) => roles.items.find((r) => r.id === id)?.name ?? id).join(', ')

  return (
    <>
      <p className="muted">{t('menus.hint')}</p>
      <form className="fields" onSubmit={add}>
        <label>
          {t('menus.description')}
          <input required value={description} maxLength={200} onChange={(e) => setDescription(e.target.value)} />
        </label>
        <label>
          {t('menus.url')}
          <input
            value={url}
            maxLength={2000}
            placeholder={t('menus.urlExample')}
            onChange={(e) => setUrl(e.target.value)}
          />
        </label>
        <label>
          {t('menus.parent')}
          <select value={parentId} onChange={(e) => setParentId(e.target.value)}>
            <option value="">{t('menus.top')}</option>
            {menu.items.map((item) => (
              <option key={item.id} value={item.id}>
                {indented(item)}
              </option>
            ))}
          </select>
        </label>
        <button type="submit">{t('form.add')}</button>
      </form>
      {(menu.failed || roles.failed || saveFailed) && (
        <p role="alert" className="error">
          {t(saveFailed ? 'error.save' : 'error.load')}
        </p>
      )}
      {menu.items.length === 0 ? (
        <p className="muted">{t('list.empty')}</p>
      ) : (
        <ul className="list">
          {menu.items.map((item) => (
            <li key={item.id} style={{ marginLeft: (depths.get(item.id) ?? 0) * 20 }}>
              <div className="group-head">
                <span>
                  <strong>{item.description}</strong>
                  <span className="muted">
                    {[item.url, roleNames(item) || t('menus.nobody'), item.predefined && t('menus.predefined')]
                      .filter(Boolean)
                      .join(' · ')}
                  </span>
                </span>
                <button
                  className="ghost"
                  aria-expanded={open === item.id}
                  onClick={() => setOpen(open === item.id ? null : item.id)}
                >
                  {t('menus.manage')}
                </button>
              </div>
              {open === item.id && (
                <Details
                  api={api}
                  item={item}
                  roles={roles.items}
                  parents={menu.items.filter((other) => !isUnder(menu.items, other, item.id))}
                  label={indented}
                  save={save}
                />
              )}
            </li>
          ))}
        </ul>
      )}
    </>
  )
}

/** The role of a new menu item, `menu:<description>`: names are unique, so a number is added when taken. */
async function createRole(api: Api, description: string) {
  for (let n = 1; ; n++) {
    const suffix = n > 1 ? ` (${n})` : ''
    const result = await api.identity.POST('/v1/tenants/{tenantId}/roles', {
      params: { path: { tenantId } },
      body: { name: `menu:${description}`.slice(0, 100 - suffix.length).trim() + suffix },
    })
    if (result.response.status !== 409 || n === 20) return result
  }
}

/** Whether `item` is `id` or one of its descendants: it cannot become the parent of `id`. */
function isUnder(items: Item[], item: Item, id: string): boolean {
  if (item.id === id) return true
  const parent = items.find((other) => other.id === item.parentId)
  return parent ? isUnder(items, parent, id) : false
}

// What can be changed of an item. Of a default one, only notes and position.
function Details({
  api,
  item,
  roles,
  parents,
  label,
  save,
}: {
  api: Api
  item: Item
  roles: Role[]
  parents: Item[]
  label: (item: Item) => string
  save: (call: () => Promise<{ response: Response }>) => Promise<boolean>
}) {
  const { t } = useI18n()
  const [description, setDescription] = useState(item.description)
  const [url, setUrl] = useState(item.url ?? '')
  const [parentId, setParentId] = useState(item.parentId ?? '')
  const [notes, setNotes] = useState(item.notes ?? '')
  const [position, setPosition] = useState(String(item.position))
  const path = { tenantId, menu_item_id: item.id }

  async function change(event: FormEvent) {
    event.preventDefault()
    const own = { description: description.trim(), url: url.trim() || null, parentId: parentId || null }
    await save(() =>
      api.identity.PATCH('/v1/tenants/{tenantId}/menu-items/{menu_item_id}', {
        params: { path },
        body: { notes: notes.trim() || null, position: Number(position), ...(item.predefined ? {} : own) },
      }),
    )
  }

  return (
    <div className="group-members">
      <form className="fields" onSubmit={change}>
        {!item.predefined && (
          <>
            <label>
              {t('menus.description')}
              <input required value={description} maxLength={200} onChange={(e) => setDescription(e.target.value)} />
            </label>
            <label>
              {t('menus.url')}
              <input value={url} maxLength={2000} onChange={(e) => setUrl(e.target.value)} />
            </label>
            <label>
              {t('menus.parent')}
              <select value={parentId} onChange={(e) => setParentId(e.target.value)}>
                <option value="">{t('menus.top')}</option>
                {parents.map((other) => (
                  <option key={other.id} value={other.id}>
                    {label(other)}
                  </option>
                ))}
              </select>
            </label>
          </>
        )}
        <label>
          {t('menus.position')}
          <input
            type="number"
            required
            min={0}
            max={1000000}
            value={position}
            onChange={(e) => setPosition(e.target.value)}
          />
        </label>
        <label>
          {t('menus.notes')}
          <textarea value={notes} maxLength={2000} rows={2} onChange={(e) => setNotes(e.target.value)} />
        </label>
        <button type="submit">{t('menus.save')}</button>
      </form>
      {roles.length === 0 ? (
        <p className="muted">{t('menus.noRoles')}</p>
      ) : (
        <fieldset disabled={item.predefined}>
          <legend>{t('menus.roles')}</legend>
          {roles.map((role) => (
            <label key={role.id}>
              <input
                type="checkbox"
                checked={item.roleIds.includes(role.id)}
                onChange={(e) => {
                  const options = { params: { path: { ...path, role_id: role.id } } }
                  const route = '/v1/tenants/{tenantId}/menu-items/{menu_item_id}/roles/{role_id}'
                  void save(() =>
                    e.target.checked ? api.identity.PUT(route, options) : api.identity.DELETE(route, options),
                  )
                }}
              />{' '}
              {role.name}
            </label>
          ))}
        </fieldset>
      )}
      {!item.predefined && (
        <p>
          <button
            className="ghost"
            onClick={() =>
              void save(() =>
                api.identity.DELETE('/v1/tenants/{tenantId}/menu-items/{menu_item_id}', { params: { path } }),
              )
            }
          >
            {t('menus.delete')}
          </button>
        </p>
      )}
    </div>
  )
}
