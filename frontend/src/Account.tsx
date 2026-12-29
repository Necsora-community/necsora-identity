import { useRef, type ReactNode } from 'react'

import { initials } from './avatar'
import { useI18n } from './i18n'
import type { AvatarControls } from './useAvatar'

type Props = {
  userName: string
  avatar: AvatarControls
  /** Email and password: absent when the app runs without sign-in. */
  credentials?: ReactNode
}

// The page of who signed in: profile photo, email and password.
export default function Account({ userName, avatar, credentials }: Props) {
  const { t } = useI18n()
  const fileRef = useRef<HTMLInputElement>(null)

  return (
    <div className="account">
      <section className="account-card">
        <div className="profile-photo">
          <span className="avatar avatar-lg" aria-hidden="true">
            {avatar.url ? <img className="avatar-img" src={avatar.url} alt="" /> : initials(userName)}
          </span>
          <div className="profile-photo-actions">
            <strong>{userName}</strong>
            <input
              ref={fileRef}
              type="file"
              accept="image/jpeg,image/png,image/webp"
              hidden
              aria-label={t('avatar.upload')}
              onChange={(e) => {
                const file = e.target.files?.[0]
                e.target.value = '' // the same file can be chosen again
                if (file) void avatar.upload(file)
              }}
            />
            <div className="row">
              <button type="button" className="ghost" disabled={avatar.busy} onClick={() => fileRef.current?.click()}>
                {avatar.busy ? t('avatar.busy') : t(avatar.url ? 'avatar.change' : 'avatar.upload')}
              </button>
              {avatar.url && (
                <button type="button" className="ghost" disabled={avatar.busy} onClick={() => void avatar.remove()}>
                  {t('avatar.remove')}
                </button>
              )}
            </div>
            {avatar.error && (
              <p role="alert" className="error">
                {t(`avatar.error.${avatar.error}`)}
              </p>
            )}
          </div>
        </div>
      </section>
      {credentials ?? <p className="muted">{t('account.noSignIn')}</p>}
    </div>
  )
}
