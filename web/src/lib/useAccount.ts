import { useSyncExternalStore } from 'react'
import { useAuth } from 'react-oidc-context'
import { cognito, devLogin, signIn, signOut } from './auth'

export interface Account { kind: 'account' | 'local' | 'guest'; email: string | null; loading: boolean; signIn: typeof signIn; signOut: typeof signOut }

// cognito is fixed when the app loads, so the same hook is called on every render.
const useOidc = cognito ? useAuth : () => null

export function useAccount(): Account {
  const oidc = useOidc()
  const dev = useSyncExternalStore(devLogin.subscribe, devLogin.get)
  const base = { signIn, signOut, loading: oidc?.isLoading ?? false }
  if (dev) return { ...base, kind: 'local', email: dev }
  if (oidc?.isAuthenticated) return { ...base, kind: 'account', email: (oidc.user?.profile.email as string | undefined) ?? 'your account' }
  return { ...base, kind: 'guest', email: null }
}
