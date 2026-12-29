import type { ReactNode } from 'react'

import { useI18n } from './i18n'

type Props = {
  userName: string
  /** Email and password: absent when the app runs without sign-in. */
  credentials?: ReactNode
}

// The page of who signed in: name, email and password.
export default function Account({ userName, credentials }: Props) {
  const { t } = useI18n()

  return (
    <div className="account">
      <section className="account-card">
        <strong>{userName}</strong>
      </section>
      {credentials ?? <p className="muted">{t('account.noSignIn')}</p>}
    </div>
  )
}
