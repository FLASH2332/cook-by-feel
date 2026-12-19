import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { useAccount } from '../lib/useAccount'
import { CONNECTED, checkNow, connect, disconnect, getUpcoming, getView, parseLeads, saveSettings, type CalendarView, type Provider, type UpItem, type Upcoming } from '../services/calendar'

const when = (iso: string) => new Date(`${iso}T00:00`).toLocaleDateString(undefined, { weekday: 'short', day: 'numeric', month: 'short' })
const away = (d: number) => (d === 0 ? 'today' : d === 1 ? 'tomorrow' : `in ${d} days`)

export default function Calendar() {
  const acct = useAccount()
  const signedIn = acct.kind !== 'guest'
  const [view, setView] = useState<CalendarView | null>(null)
  const [up, setUp] = useState<Upcoming | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [note, setNote] = useState<string | null>(null)
  const [leads, setLeads] = useState('7, 1')
  const fail = (e: Error) => setError(e.message)

  const show = useCallback((v: CalendarView) => { setView(v); setLeads(v.settings.leadDays.join(', ')) }, [])
  useEffect(() => { getUpcoming().then(setUp).catch(fail) }, [view?.settings.calendarId, view?.connected])
  useEffect(() => { if (signedIn && !acct.loading) getView().then(show).catch(fail) }, [signedIn, acct.loading, show])

  // App-level code finished a connection (the return lands on Home, not here): show the result.
  useEffect(() => {
    const done = (e: Event) => { const err = (e as CustomEvent<string | null>).detail; if (err) setError(err); else if (signedIn) getView().then(show).catch(fail) }
    window.addEventListener(CONNECTED, done)
    return () => window.removeEventListener(CONNECTED, done)
  }, [signedIn, show])

  if (!signedIn && !acct.loading) {   // nothing else to do for guests
    return <Shell><p className="note">Sign in to connect your calendar. <Link to="/account">Sign in</Link></p><UpList up={up} /></Shell>
  }

  async function change(s: Parameters<typeof saveSettings>[0]) {
    setError(null)
    try { show(await saveSettings(s)) } catch (e) { fail(e as Error) }
  }

  return (
    <Shell>
      {error && <p className="error" role="alert">{error}</p>}
      {note && <p className="note" role="status">{note}</p>}
      {view && !view.available && <p className="note">Calendar isn't set up yet. Festival reminders below still work.</p>}
      {view && !view.connected && view.available && (
        <section>
          <h2>Connect a calendar</h2>
          <p className="muted">Andaaz reads one calendar you choose, only to find dinners, birthdays and gatherings. It never changes anything.</p>
          <div className="row">
            {(['google', 'microsoft'] as Provider[]).map((p) => (
              <button key={p} className="btn" onClick={() => void connect(p).catch(fail)}>{p === 'google' ? 'Connect Google Calendar' : 'Connect Outlook'}</button>
            ))}
          </div>
        </section>
      )}
      {view?.connected && (
        <section>
          <h2>{view.provider === 'microsoft' ? 'Outlook' : 'Google'} calendar{view.email ? `: ${view.email}` : ''}</h2>
          {view.expired && (
            <p className="error" role="alert">Reconnect your calendar.{' '}
              {(['google', 'microsoft'] as Provider[]).map((p) => <button key={p} className="btn btn-quiet" onClick={() => void connect(p).catch(fail)}>{p === 'google' ? 'Google' : 'Outlook'}</button>)}</p>
          )}
          {view.error && <p className="error" role="alert">{view.error}</p>}
          {!view.expired && (
            <label className="field">
              <span>Calendar to read</span>
              <select value={view.settings.calendarId ?? ''} onChange={(e) => void change({ calendarId: e.target.value || null })}>
                <option value="">None yet</option>
                {view.calendars.map((c) => <option key={c.id} value={c.id}>{c.name}{c.primary ? ' (main)' : ''}</option>)}
              </select>
            </label>
          )}
        </section>
      )}
      {view && (
        <section>
          <h2>Reminders</h2>
          <label className="consent"><input type="checkbox" checked={view.settings.festivals} onChange={(e) => void change({ festivals: e.target.checked })} /><span>Remind me about festivals</span></label>
          <form className="row" onSubmit={(e) => { e.preventDefault(); const l = parseLeads(leads); if (l) void change({ leadDays: l }); else setError('Days before: up to 5 whole numbers from 0 to 30, like 7, 1') }}>
            <label className="field"><span>Days before to remind me</span><input value={leads} onChange={(e) => setLeads(e.target.value)} inputMode="numeric" /></label>
            <button className="btn btn-quiet">Save</button>
          </form>
          <label className="consent"><input type="checkbox" checked={view.settings.emailOptIn} onChange={(e) => void change({ emailOptIn: e.target.checked })} /><span>Also email me at {acct.email ?? 'my address'}</span></label>
          {view.settings.emailOptIn && view.settings.emailActive === false && <p className="note">Email isn't active for this address yet. You still get the reminders in the app.</p>}
          <button className="btn btn-quiet" onClick={() => checkNow().then((r) => setNote(r.sent ? `${r.sent} new reminder${r.sent > 1 ? 's' : ''}. See the bell.` : 'Nothing new to remind you about.')).catch(fail)}>Check now</button>
        </section>
      )}
      <UpList up={up} />
      {view?.connected && (
        <p><button className="btn btn-quiet" onClick={() => { if (window.confirm('Disconnect your calendar and delete what Andaaz stored about it?')) void disconnect().then(show).catch(fail) }}>Disconnect calendar</button></p>
      )}
      {api.demo && <p className="muted">Demo data: nothing here is real.</p>}
    </Shell>
  )
}

const Shell = ({ children }: { children: React.ReactNode }) => <main><h1>Calendar</h1>{children}</main>

function UpList({ up }: { up: Upcoming | null }) {
  if (!up) return null
  return (
    <section>
      <h2>Coming up</h2>
      {up.items.length === 0 && <p className="muted">Nothing in the next 30 days.</p>}
      <ul className="notes">
        {up.items.map((i: UpItem) => (
          <li key={i.id}>
            <div className="up-item">
              <strong>{i.name}</strong> <span className="muted">{when(i.date)}, {away(i.daysUntil)}{i.kind === 'event' ? ' · from your calendar' : ''}</span>
              <ul>
                {i.suggestions.map((s) => (
                  <li key={s.dish}>
                    {s.recipeId ? <Link to={s.link}>{s.title}{s.sample ? ' (sample)' : ''}</Link> : <span>{s.dish} <Link to="/upload">Upload a video</Link></span>}
                    {s.prep && <span className="muted"> · {s.prep}</span>}
                  </li>
                ))}
              </ul>
              {i.suggestions.some((s) => s.recipeId) && <Link className="btn btn-quiet" to={i.link}>Plan this</Link>}
            </div>
          </li>
        ))}
      </ul>
    </section>
  )
}
