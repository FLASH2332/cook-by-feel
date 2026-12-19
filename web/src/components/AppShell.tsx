// The app frame: header (brand left, main links, utilities right), a back arrow on inner pages,
// and a five-tab bar at the bottom on phones. Same positions on every page.
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom'
import { useAccount } from '../lib/useAccount'
import { ElderToggle } from './ElderToggle'
import { Notifier } from './Notifier'
import './AppShell.css'

const TABS: { to: string; label: string; icon: string; end?: boolean }[] = [
  { to: '/', label: 'Home', icon: '⌂', end: true },
  { to: '/recipes', label: 'Recipes', icon: '☰' },
  { to: '/pantry', label: 'What can I cook?', icon: '🧺' },
  { to: '/family', label: "What I've learned", icon: '✎' },
  { to: '/calendar', label: 'Calendar', icon: '🗓' },
]
const ROOTS = new Set(['/', '/recipes', '/pantry', '/family', '/calendar'])
// Full-screen cooking and recording pages bring their own controls, so the tab bar steps aside.
const FULL = /^\/(live|ask\/|cook-many\/run|recipe\/[^/]+\/(cook|together))/

/** A person icon, with "Sign in" or the email beside it where there is room. */
function AccountLink() {
  const a = useAccount()
  const label = a.kind === 'guest' ? 'Sign in' : a.email ?? 'Account'
  return <Link to="/account" className="app-account" aria-label={a.kind === 'guest' ? label : `Account: ${label}`}>
    <span aria-hidden>👤</span><span className="app-account-name">{label}</span></Link>
}

export function AppHeader() {
  const { pathname } = useLocation()
  const navigate = useNavigate()
  const inner = !ROOTS.has(pathname)
  // A link opened straight into the app has no history to go back to: go up one level instead.
  const back = () => {
    if ((window.history.state?.idx ?? 0) > 0) return navigate(-1)
    const recipe = pathname.match(/^\/recipe\/[^/]+(?=\/)/)
    navigate(recipe ? recipe[0] : '/')
  }
  return (
    <header className="app-header">
      {inner && <button className="app-back" aria-label="Back" onClick={back}>←</button>}
      <Link className="app-brand" to="/">Andaaz</Link>
      <nav className="app-links" aria-label="Main">
        {TABS.filter((t) => t.to !== '/').map((t) => <NavLink key={t.to} to={t.to}>{t.label}</NavLink>)}
      </nav>
      <div className="app-utils"><Notifier /><AccountLink /><ElderToggle /></div>
    </header>
  )
}

export function TabBar() {
  const { pathname } = useLocation()
  if (FULL.test(pathname)) return null
  return (
    <nav className="tab-bar" aria-label="Main">
      {TABS.map((t) => (
        <NavLink key={t.to} to={t.to} end={t.end}>
          <span aria-hidden className="tab-icon">{t.icon}</span>
          <span className="tab-label">{t.label}</span>
        </NavLink>
      ))}
    </nav>
  )
}
