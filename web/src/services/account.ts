// Wave B client: account (see docs/superpowers/specs/2026-12-19-wave-b-design.md).
import { call } from '../api'

/** After signing in: the guest's recipes and family data become the account's. Safe to repeat. */
export const claimGuest = (guestId: string) => call<{ moved: number }>('POST', '/account/claim-guest', { guestId })

/** Once per sign-in in this browser: turns on festival reminders for the account. */
export const hello = () => call<{ ok: boolean }>('POST', '/account/hello', {})

/** The owner offers a recipe to everyone, guests included, or stops. */
export const setSample = (id: string, sample: boolean) => call<{ sample: boolean }>('PATCH', `/recipes/${id}/sample`, { sample })

// OAuth returns: ?code=&state= arrives before the #. A state starting with "nylas." or "swiggy." belongs to that
// feature; anything else is the login library's and stays in the address for it.
const FEATURES = ['nylas', 'swiggy']
type Handler = (params: URLSearchParams) => void
const handlers = new Map<string, Handler>()
const waiting = new Map<string, URLSearchParams>()

/** Run once at startup, before the app renders: take a feature's return out of the address. */
export function captureOAuthReturn(): void {
  const params = new URLSearchParams(window.location.search)
  const state = params.get('state') ?? ''
  const prefix = FEATURES.find((f) => state.startsWith(`${f}.`))
  if (!prefix) return
  waiting.set(prefix, params)
  window.history.replaceState({}, '', window.location.pathname + window.location.hash)
}

/** A feature asks to hear about its own return (now if it already happened). Returns an unsubscribe function. */
export function onOAuthReturn(prefix: string, handler: Handler): () => void {
  handlers.set(prefix, handler)
  const params = waiting.get(prefix)
  if (params) { waiting.delete(prefix); handler(params) }
  return () => { if (handlers.get(prefix) === handler) handlers.delete(prefix) }
}
