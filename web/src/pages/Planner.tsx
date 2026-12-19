// Weekly planner: put recipes on days, then one calendar file and one shopping list for the week.
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { CalendarLinks } from '../components/CalendarLinks'
import { loadRecent, type Recent } from '../components/recent'
import { download, mergeShopping, planEvents, toIcs } from '../lib/export'
import type { Festival, Plan } from '../types'
import './Plan.css'
import './Planner.css'

interface Entry { id: string; title: string; servings: number }
type Week = Record<string, Entry[]>

const KEY = 'andaaz-week'
const SERVE = '12:30' // every dish is planned for lunch
const DEFAULT_SERVINGS = 4
const day = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
const addDays = (iso: string, n: number) => { const d = new Date(`${iso}T00:00`); d.setDate(d.getDate() + n); return day(d) }

export default function Planner() {
  const [start, setStart] = useState(() => day(new Date()))
  const [week, setWeek] = useState<Week>(() => JSON.parse(localStorage.getItem(KEY) ?? '{}'))
  const [festivals, setFestivals] = useState<Festival[]>([])
  const [plans, setPlans] = useState<{ entry: Entry; date: string; plan: Plan }[] | null>(null)
  const [errors, setErrors] = useState<string[]>([])
  const results = useRef<HTMLDivElement>(null)
  useEffect(() => { if (plans?.length) results.current?.scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'start' }) }, [plans])
  const [busy, setBusy] = useState(false)
  const [library, setLibrary] = useState<Recent[]>([])
  const seen = loadRecent()   // opened on this phone first, then the family library (a new phone has none opened)
  const recent: Recent[] = [...seen, ...library.filter((l) => !seen.some((r) => r.id === l.id))]
  if (!recent.length && api.demo) recent.push({ id: 'demo-pongal', title: 'Sakkarai pongal' })

  useEffect(() => {
    api.recipes().then((l) => setLibrary(l.filter((x) => x.title && (x.status === 'READY' || x.status === 'ASKING'))
      .map((x) => ({ id: x.id, title: x.title! })))).catch(() => {}) // the picker still has the recipes opened here
  }, [])
  useEffect(() => { api.festivals().then(setFestivals).catch((e: Error) => setErrors([e.message])) }, [])

  const days = Array.from({ length: 7 }, (_, n) => addDays(start, n))
  const save = (w: Week) => { setWeek(w); setPlans(null); localStorage.setItem(KEY, JSON.stringify(w)) }
  const festivalOn = (d: string) => festivals.find((f) => f.date === d && f.id !== 'sunday-lunch')
  const put = (d: string, r: Recent) =>
    save({ ...week, [d]: [...(week[d] ?? []), { ...r, servings: festivalOn(d)?.defaultServings ?? DEFAULT_SERVINGS }] })
  const change = (d: string, n: number, e: Partial<Entry> | null) =>
    save({ ...week, [d]: (week[d] ?? []).flatMap((x, i) => (i !== n ? [x] : e ? [{ ...x, ...e }] : [])) })

  async function make() {
    setBusy(true)
    const jobs = days.flatMap((d) => (week[d] ?? []).map((entry) => ({ entry, date: d })))
    const done = await Promise.allSettled(jobs.map((j) =>
      api.plan(j.entry.id, j.entry.servings, new Date(`${j.date}T${SERVE}`).toISOString())))
    setPlans(done.flatMap((r, n) => (r.status === 'fulfilled' ? [{ ...jobs[n], plan: r.value }] : [])))
    setErrors(done.flatMap((r, n) => (r.status === 'rejected'
      ? [`${jobs[n].entry.title} on ${jobs[n].date}: ${(r.reason as Error).message}`] : [])))
    setBusy(false)
  }

  const label = (d: string) => new Date(`${d}T00:00`).toLocaleDateString(undefined, { weekday: 'short', day: 'numeric', month: 'short' })
  const short = (d: string) => new Date(`${d}T00:00`).toLocaleDateString(undefined, { day: 'numeric', month: 'short' })
  const shopping = plans && mergeShopping(plans.map((p) => p.plan.shopping))
  const count = days.reduce((n, d) => n + (week[d]?.length ?? 0), 0)

  return (
    <main className="plan planner">
      <h1>Plan the week</h1>
      <p className="muted">Pick from your family's recipes. Every dish is planned for lunch at {SERVE}.</p>
      <div className="week-nav">
        <button className="btn btn-quiet" onClick={() => setStart(addDays(start, -7))}>‹ Earlier</button>
        <b>{short(days[0])} – {short(days[6])}</b>
        <button className="btn btn-quiet" onClick={() => setStart(addDays(start, 7))}>Later ›</button>
      </div>
      {!recent.length && <p className="note">No recipes yet. Upload a video first; it will show up here to plan.</p>}

      <ol className="week">
        {days.map((d) => {
          const f = festivalOn(d), sunday = new Date(`${d}T00:00`).getDay() === 0
          return (
            <li key={d} className={f ? 'is-festival' : sunday ? 'is-sunday' : ''}>
              <header><b>{label(d)}</b>{f ? <span className="chip">{f.name}</span> : sunday && <span className="chip chip-leaf">Sunday lunch</span>}</header>
              {(week[d] ?? []).map((e, n) => (
                <div className="entry" key={`${e.id}-${n}`}>
                  <span>{e.title}</span>
                  <label>for <input type="number" min={1} max={500} value={e.servings}
                    onChange={(ev) => change(d, n, { servings: Number(ev.target.value) })} /></label>
                  <button className="link-btn" onClick={() => change(d, n, null)} aria-label={`Remove ${e.title}`}>Remove</button>
                </div>
              ))}
              {recent.length > 0 && (
                <select value="" aria-label={`Add a recipe on ${label(d)}`}
                  onChange={(ev) => { const r = recent.find((x) => x.id === ev.target.value); if (r) put(d, r) }}>
                  <option value="">+ Add a recipe</option>
                  {recent.map((r) => <option key={r.id} value={r.id}>{r.title}</option>)}
                </select>
              )}
            </li>
          )
        })}
      </ol>

      <button className="btn" disabled={!count || busy} onClick={make}>{busy ? 'Planning…' : `Plan ${count} dish${count === 1 ? '' : 'es'}`}</button>
      {errors.map((e) => <p key={e} className="error" role="alert">{e}</p>)}

      {plans && plans.length > 0 && (<>
        <div ref={results} className="results-anchor" />
        <section>
          <h2>Shopping for the week</h2>
          <ul className="scaled">
            {shopping!.map((s) => <li key={s.name}><span>{s.name}</span><span>{s.metric && s.metric !== s.amount ? s.amount : ''}</span><b>{s.metric ?? s.amount}</b></li>)}
          </ul>
        </section>
        <div className="plan-actions">
          <button className="btn" onClick={() => download('andaaz week.ics',
            toIcs(plans.flatMap((p) => planEvents(p.plan, `${p.entry.id}-${p.date}`))), 'text/calendar')}>Add the week to calendar</button>
          {plans.map((p) => <Link key={`${p.entry.id}-${p.date}`} to={`/recipe/${p.entry.id}/plan`}>{p.entry.title}, {label(p.date)}</Link>)}
        </div>
        <section>
          <h2>Add one step at a time</h2>
          <p className="muted">Opens the step in your Google or Outlook calendar, where you are already signed in.</p>
          {plans.map((p) => (
            <details key={`${p.entry.id}-${p.date}`}>
              <summary>{p.entry.title}, {label(p.date)}</summary>
              <ul className="cal-list">
                {planEvents(p.plan, `${p.entry.id}-${p.date}`).map((e) => (
                  <li key={e.uid}><span>{new Date(e.start).toLocaleTimeString(undefined, { hour: 'numeric', minute: '2-digit' })} {e.title}</span>
                    <CalendarLinks event={e} /></li>
                ))}
              </ul>
            </details>
          ))}
        </section>
      </>)}
    </main>
  )
}
