import { useEffect, useState, type ReactNode } from 'react'
import { AuthProvider } from 'react-oidc-context'
import { HashRouter, Link, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import { api } from './api'
import Account from './pages/Account'
import Ask from './pages/Ask'
import Calendar from './pages/Calendar'
import Cook from './pages/Cook'
import CookMany from './pages/CookMany'
import CookManyRun from './pages/CookManyRun'
import Family from './pages/Family'
import Groceries from './pages/Groceries'
import Home from './pages/Home'
import Live from './pages/Live'
import Notifications from './pages/Notifications'
import Pantry from './pages/Pantry'
import Plan from './pages/Plan'
import Planner from './pages/Planner'
import Recipe from './pages/Recipe'
import Together from './pages/Together'
import Upload from './pages/Upload'
import { Notifier } from './components/Notifier'
import { ElderToggle } from './components/ElderToggle'
import { useElderRoot } from './lib/elder'
import { registerTool } from './lib/uiTools'
import { forgetGuest, hasGuest, onSignInNeeded, userManager } from './lib/auth'
import { useAccount } from './lib/useAccount'
import { claimGuest, hello } from './services/account'

const PAGES: Record<string, string> = { home: '/', upload: '/upload', live: '/live', family: '/family', planner: '/planner',
  pantry: '/pantry', recipe: '/recipe/:id', plan: '/recipe/:id/plan', cook: '/recipe/:id/cook',
  groceries: '/groceries', calendar: '/calendar', cook_many: '/cook-many' }

/** The app shell's tool: go to a page (the recipe pages are the current recipe's). */
function NavTools() {
  const navigate = useNavigate(), { pathname } = useLocation()
  const id = pathname.match(/^\/recipe\/([^/]+)/)?.[1]
  useEffect(() => registerTool({
    name: 'navigate', description: 'Open another page of the app. recipe, plan and cook are for the current recipe.',
    inputSchema: { type: 'object', properties: { page: { type: 'string', enum: Object.keys(PAGES) } }, required: ['page'] },
    execute: (a) => {
      const path = PAGES[a.page as string]
      if (path.includes(':id') && !id) throw new Error('No recipe is open.')
      navigate(path.replace(':id', id ?? ''))
      return `Opened ${a.page}.`
    },
  }), [navigate, id])
  return null
}

/** Top-nav link: "Sign in" for guests, the email once signed in. */
function AccountLink() {
  const a = useAccount()
  return <Link to="/account">{a.kind === 'guest' ? 'Sign in' : a.email}</Link>
}

/** Once someone signs in, the recipes they made as a guest move to their account (safe to repeat). */
function ClaimGuest() {
  const { kind, email } = useAccount()
  useEffect(() => {
    if (api.demo || kind === 'guest' || localStorage.getItem('andaaz-hello') === email) return
    hello().then(() => localStorage.setItem('andaaz-hello', email ?? '')).catch(() => {}) // tries again next time
  }, [kind, email])
  useEffect(() => {
    if (api.demo || kind === 'guest' || !hasGuest()) return
    const id = localStorage.getItem('andaaz-guest')!
    claimGuest(id).then(forgetGuest).catch(() => {}) // not claimed: try again next time
  }, [kind])
  return null
}

/** A request came back 401 for a signed-in person: say so instead of showing a raw error. */
function SignInPrompt() {
  const [open, setOpen] = useState(false)
  useEffect(() => onSignInNeeded(() => setOpen(true)), [])
  if (!open) return null
  return (
    <p className="note" role="alert">
      Your sign-in has run out. <Link to="/account" onClick={() => setOpen(false)}>Sign in again</Link>{' '}
      <button className="link-btn" onClick={() => setOpen(false)}>Dismiss</button>
    </p>
  )
}

// After Cognito sends the browser back with ?code=&state=, the library finishes the sign-in; then tidy the address.
const signedIn = (user: { url_state?: unknown } | void) => {
  window.history.replaceState({}, '', window.location.pathname)
  if (user && typeof user.url_state === 'string') window.location.hash = user.url_state
}
const Auth = ({ children }: { children: ReactNode }) =>
  userManager ? <AuthProvider userManager={userManager} onSigninCallback={signedIn}>{children}</AuthProvider> : <>{children}</>

// Hash routes so any static host (Amplify, S3) serves deep links without rewrites.
export default function App() {
  useElderRoot()
  return (
    <Auth><HashRouter>
      <NavTools />
      <ClaimGuest />
      {api.demo && <div className="demo-banner">Demo data: no video is processed, answers are canned.</div>}
      <nav className="top-nav"><Link to="/">Andaaz</Link><Link to="/family">What I've learned</Link><Link to="/calendar">Calendar</Link><AccountLink /><Notifier /><ElderToggle /></nav>
      <SignInPrompt />
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/upload" element={<Upload />} />
        <Route path="/live" element={<Live />} />
        <Route path="/recipe/:id" element={<Recipe />} />
        <Route path="/recipe/:id/plan" element={<Plan />} />
        <Route path="/recipe/:id/cook" element={<Cook />} />
        <Route path="/recipe/:id/together" element={<Together />} />
        <Route path="/ask/:token" element={<Ask />} />
        <Route path="/family" element={<Family />} />
        <Route path="/planner" element={<Planner />} />
        <Route path="/pantry" element={<Pantry />} />
        <Route path="/account" element={<Account />} />
        <Route path="/calendar" element={<Calendar />} />
        <Route path="/notifications" element={<Notifications />} />
        <Route path="/groceries" element={<Groceries />} />
        <Route path="/cook-many" element={<CookMany />} />
        <Route path="/cook-many/run" element={<CookManyRun />} />
        <Route path="*" element={<main><h1>Page not found</h1><p><Link to="/">Back to the start</Link></p></main>} />
      </Routes>
    </HashRouter></Auth>
  )
}
