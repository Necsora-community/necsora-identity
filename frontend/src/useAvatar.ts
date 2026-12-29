import { useCallback, useEffect, useState } from 'react'

import type { Api } from './api/client'
import { resizeToJpeg } from './avatar'

export type AvatarError = 'type' | 'size' | 'generic'

const MAX_INPUT_BYTES = 10 * 1024 * 1024 // the original may be large: it is shrunk here

const toDataUrl = async (blob: Blob) => {
  const bytes = new Uint8Array(await blob.arrayBuffer())
  let binary = ''
  for (const byte of bytes) binary += String.fromCharCode(byte)
  return `data:${blob.type};base64,${btoa(binary)}`
}

// The profile photo. It is shown as a data URL: the CSP allows `data:` and not the API origin.
export function useAvatar(api: Api) {
  const [url, setUrl] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<AvatarError | null>(null)

  useEffect(() => {
    let active = true
    void (async () => {
      // 404 means no photo yet: the initials stay
      const { data, response } = await api.register.GET('/v1/me/avatar', { parseAs: 'blob' })
      if (response.ok && data && active) setUrl(await toDataUrl(data as Blob))
    })().catch(() => undefined)
    return () => {
      active = false
    }
  }, [api])

  const upload = useCallback(
    async (file: File) => {
      setError(null)
      if (!file.type.startsWith('image/') || file.type === 'image/svg+xml') return setError('type')
      if (file.size > MAX_INPUT_BYTES) return setError('size')
      setBusy(true)
      try {
        let jpeg: Blob
        try {
          jpeg = await resizeToJpeg(file)
        } catch {
          return setError('type') // the browser cannot read it as an image
        }
        const { response } = await api.register.PUT('/v1/me/avatar', {
          body: jpeg as unknown as string,
          bodySerializer: () => jpeg,
          headers: { 'Content-Type': 'image/jpeg' },
          parseAs: 'text',
        })
        if (!response.ok) return setError(response.status === 413 ? 'size' : response.status === 415 ? 'type' : 'generic')
        setUrl(await toDataUrl(jpeg))
      } catch {
        setError('generic')
      } finally {
        setBusy(false)
      }
    },
    [api],
  )

  const remove = useCallback(async () => {
    setError(null)
    setBusy(true)
    try {
      const { response } = await api.register.DELETE('/v1/me/avatar')
      if (response.ok) setUrl(null)
      else setError('generic')
    } catch {
      setError('generic')
    } finally {
      setBusy(false)
    }
  }, [api])

  return { url, busy, error, upload, remove }
}

export type AvatarControls = ReturnType<typeof useAvatar>
