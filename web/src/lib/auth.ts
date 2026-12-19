// Who is using the app: a Cognito account (oidc-client-ts does the OAuth flow), the local test login, or a guest.
import { UserManager, WebStorageStateStore, type User } from 'oidc-client-ts'

const env = import.meta.env
export const cognito = env.VITE_COGNITO_AUTHORITY && env.VITE_COGNITO_CLIENT_ID && env.VITE_COGNITO_DOMAIN
  ? { authority: env.VITE_COGNITO_AUTHORITY as string, clientId: env.VITE_COGNITO_CLIENT_ID as string,
      domain: (env.VITE_COGNITO_DOMAIN as string).replace(/\/$/, '') }
  : null

/** The page Cognito sends people back to (HashRouter: the part before the #). */
const home = () => window.location.origin + window.location.pathname

export const userManager = cognito
  ? new UserManager({
      authority: cognito.authority, client_id: cognito.clientId, redirect_uri: home(), post_logout_redirect_uri: home(),
      response_type: 'code', scope: 'openid email profile aws.cognito.signin.user.admin',
      userStore: new WebStorageStateStore({ store: window.localStorage }), automaticSilentRenew: true,
    })
  : null

/** True when the API runs on this computer (scripts/local.py), where the "local test login" is allowed. */
export const localApi = /^https?:\/\/(localhost|127\.0\.0\.1|\[::1\])(:|\/|$)/.test((env.VITE_API_URL as string | undefined) ?? '')

const GUEST = 'andaaz-guest', DEV = 'andaaz-dev-login', CHANGED = 'andaaz-auth', NEEDED = 'andaaz-sign-in-needed'
const emit = (name: string) => window.dispatchEvent(new Event(name))

/** A random id kept in this browser; guests send it so their recipes stay theirs. */
export function guestId(): string {
  let id = window.localStorage.getItem(GUEST)
  if (!id || !/^[0-9a-f]{32}$/.test(id)) {
    id = Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => b.toString(16).padStart(2, '0')).join('')
    window.localStorage.setItem(GUEST, id)
  }
  return id
}
export const forgetGuest = () => window.localStorage.removeItem(GUEST)
export const hasGuest = () => window.localStorage.getItem(GUEST) !== null

/** The local test login (only the local API accepts it). */
export const devLogin = {
  get: () => window.localStorage.getItem(DEV),
  set(email: string | null) {
    if (email) window.localStorage.setItem(DEV, email); else window.localStorage.removeItem(DEV)
    emit(CHANGED)
  },
  subscribe(fn: () => void) { window.addEventListener(CHANGED, fn); return () => window.removeEventListener(CHANGED, fn) },
}

export const SIGN_IN_AGAIN = 'Your sign-in has run out. Please sign in again.'
/** Tell the app to show its "sign in again" prompt. */
export const signInNeeded = () => emit(NEEDED)
export const onSignInNeeded = (fn: () => void) => { window.addEventListener(NEEDED, fn); return () => window.removeEventListener(NEEDED, fn) }

/** The bearer token to send, or null for a guest. An expired token is renewed by the library; if it cannot be, throws. */
export async function bearer(): Promise<string | null> {
  const dev = devLogin.get()
  if (dev) return `dev:${dev}`
  const user: User | null = userManager ? await userManager.getUser() : null
  if (!user) return null
  if (!user.expired) return user.access_token
  try {
    return (await userManager!.signinSilent())!.access_token
  } catch {
    await userManager!.removeUser()
    signInNeeded()
    throw new Error(SIGN_IN_AGAIN)
  }
}

export function signIn() {
  return userManager?.signinRedirect({ url_state: window.location.hash })
}

export async function signOut() {
  devLogin.set(null)
  if (!userManager || !cognito) return
  await userManager.removeUser()
  // Cognito ends its own session at /logout; the library's end-session redirect is not used.
  window.location.assign(`${cognito.domain}/logout?client_id=${encodeURIComponent(cognito.clientId)}&logout_uri=${encodeURIComponent(home())}`)
}
