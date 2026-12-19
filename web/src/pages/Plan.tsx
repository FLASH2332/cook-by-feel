import { useEffect, useRef, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { api } from '../api'
import { household, metric } from '../components/format'
import { CalendarLinks } from '../components/CalendarLinks'
import { GroceryLinks } from '../components/GroceryLinks'
import { addReminder, loadReminders, removeReminder, type Reminder } from '../components/reminders'
import { download, planEvents, toIcs } from '../lib/export'
import type { Appliance, Festival, Plan as PlanT, TimelineItem } from '../types'
import './Plan.css'

const APPLIANCES: [Appliance, string][] = [
  ['pressure_cooker', 'Pressure cooker'], ['open_pot', 'Open pot'], ['electric_cooker', 'Electric rice cooker'], ['instant_pot', 'Instant Pot'],
]

const when = (iso: string) => new Date(iso).toLocaleString(undefined, { weekday: 'short', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })

export default function Plan() {
  const { id = '' } = useParams()
  const [q] = useSearchParams()   // ?date=&servings=&festival= from a calendar reminder
  const [festivals, setFestivals] = useState<Festival[]>([])
  const [festival, setFestival] = useState('')
  const [servings, setServings] = useState(18)
  const [date, setDate] = useState('2027-01-15')
  const [time, setTime] = useState('12:30')
  const [plan, setPlan] = useState<PlanT | null>(null)
  const results = useRef<HTMLDivElement>(null)
  // The result appears below the form: bring it into view when it arrives.
  useEffect(() => { if (plan) results.current?.scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'start' }) }, [plan])
  const [error, setError] = useState<string | null>(null)
  const [reminders, setReminders] = useState<Reminder[]>(loadReminders)
  const [copied, setCopied] = useState(false)
  const [appliance, setAppliance] = useState<Appliance>('pressure_cooker')

  useEffect(() => {
    api.festivals().then((fs) => {
      setFestivals(fs)
      const f = fs.find((x) => x.id === q.get('festival')) ?? fs.find((x) => x.name === 'Thai Pongal') ?? fs[0]
      if (f) pick(f)
      const d = q.get('date'), n = Number(q.get('servings'))
      if (d && /^\d{4}-\d\d-\d\d$/.test(d)) { setDate(d); if (!q.get('festival')) setFestival('') }
      if (Number.isInteger(n) && n >= 1 && n <= 500) setServings(n)
    }).catch((e: Error) => setError(e.message))
  }, [])

  function pick(f: Festival) { setFestival(f.id); setServings(f.defaultServings); setDate(f.date) }

  async function make(e: React.FormEvent) {
    e.preventDefault()
    setError(null)
    try { setPlan(await api.plan(id, servings, new Date(`${date}T${time}`).toISOString(), festival || undefined, appliance)) }
    catch (err) { setError((err as Error).message) }
  }

  const listText = plan ? `${plan.recipe.title} for ${servings}\n` +
    plan.shopping.map((s) => `- ${s.name}: ${s.amount}${s.metric && s.metric !== s.amount ? ` (${s.metric})` : ''}`).join('\n') : ''
  async function share() {
    if (navigator.share) return navigator.share({ text: listText }).catch(() => {})
    await navigator.clipboard.writeText(listText)
    setCopied(true)
  }

  async function remind(t: TimelineItem) {
    await addReminder({ id: `${id}:${t.start_at}:${t.label}`, at: t.start_at, text: t.label })
    setReminders(loadReminders())
  }
  const remindedIds = new Set(reminders.map((r) => r.id))
  const now = Date.now()
  const firstStep = plan?.timeline.findIndex((t) => t.kind === 'step') ?? -1
  const events = plan ? planEvents(plan, id) : []

  return (
    <main className="plan">
      <h1>Plan for a festival</h1>

      <form className="plan-form" onSubmit={make}>
        <label className="pf-wide">
          <span>Festival</span>
          <select value={festival} onChange={(e) => { const f = festivals.find((x) => x.id === e.target.value); if (f) pick(f); else setFestival('') }}>
            {festivals.map((f) => <option key={f.id} value={f.id}>{f.name}, {new Date(`${f.date}T00:00`).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' })}</option>)}
            <option value="">No festival, just a date</option>
          </select>
        </label>
        <div className="pf-wide">
          <span>People</span>
          <div className="stepper">
            <button type="button" onClick={() => setServings((n) => Math.max(1, n - 1))} aria-label="One fewer person">−</button>
            <output aria-live="polite">{servings}</output>
            <button type="button" onClick={() => setServings((n) => n + 1)} aria-label="One more person">+</button>
          </div>
        </div>
        <label><span>Serve on</span><input type="date" value={date} onChange={(e) => setDate(e.target.value)} required /></label>
        <label><span>at</span><input type="time" value={time} onChange={(e) => setTime(e.target.value)} required /></label>
        <div className="pf-wide">
          <span>Cooking in</span>
          <div className="appliances" role="group" aria-label="Cooking in">
            {APPLIANCES.map(([a, label]) => (
              <button key={a} type="button" aria-pressed={appliance === a} onClick={() => setAppliance(a)}>{label}</button>
            ))}
          </div>
        </div>
        <button className="btn pf-wide">Make the plan</button>
      </form>
      {error && <p className="error" role="alert">{error}</p>}

      {plan && (<>
        <div ref={results} className="results-anchor" />
        <section>
          <h2>For {servings} people</h2>
          <ul className="scaled">
            {plan.recipe.ingredients.map((i) => (
              <li key={i.id}><span>{i.name}</span>
                <span>{metric(i.amount) && household(i.amount) !== metric(i.amount) ? household(i.amount) : ''}</span>
                <b>{metric(i.amount) ?? household(i.amount) ?? i.amount.phrase}</b></li>
            ))}
          </ul>
          <p className="muted">Scaled from the recipe in the video. Cooking times are not scaled; a bigger pot may need longer.</p>
        </section>

        <section>
          <h2>Shopping list</h2>
          <pre className="shopping">{listText}</pre>
          <button className="btn btn-quiet" onClick={share}>{copied ? 'Copied' : 'Share the list'}</button>
          <Link className="btn btn-quiet" to={`/groceries?recipe=${id}&servings=${plan.recipe.servings}`}>Fill a grocery cart for {plan.recipe.servings}</Link>
          <GroceryLinks items={plan.shopping} ingredients={plan.recipe.ingredients} />
        </section>

        <section>
          <h2>Timeline</h2>
          <ol className="timeline">
            {plan.timeline.map((t, n) => {
              const rid = `${id}:${t.start_at}:${t.label}`
              return (
                <li key={rid} className={`tl-${t.kind}`}>
                  <time dateTime={t.start_at}>{when(t.start_at)}</time>
                  <p>{t.kind === 'prep' && <span className="chip">ahead</span>} {t.label}</p>
                  {t.note && <p className="tl-note">{t.note}</p>}
                  <CalendarLinks event={events[n]} />
                  {(t.kind === 'prep' || n === firstStep) && new Date(t.start_at).getTime() > now && (remindedIds.has(rid)
                    ? <span className="chip chip-leaf">reminder set</span>
                    : <button className="link-btn" onClick={() => remind(t)}>Remind me</button>)}
                </li>
              )
            })}
          </ol>
          <div className="plan-actions">
            <button className="btn" onClick={() => download(`${plan.recipe.title} plan.ics`, toIcs(events), 'text/calendar')}>
              Add to calendar</button>
            <Link to="/planner">Plan the whole week</Link>
          </div>
          <p className="muted">The calendar file puts every step in your phone's calendar with a reminder, so it rings even when Andaaz is closed.
            “Add to Google / Outlook” opens one step in your own calendar, where you are already signed in. Changes you make there do not come back to Andaaz.</p>
        </section>
      </>)}

      {reminders.length > 0 && (
        <section>
          <h2>Your reminders</h2>
          <p className="muted">They go off only while Andaaz is open in a tab on this device.</p>
          <ul className="reminders">
            {reminders.map((r) => (
              <li key={r.id}>
                <span><b>{when(r.at)}</b> {r.text}</span>
                <span className={`chip ${new Date(r.at).getTime() > now ? '' : 'chip-plain'}`}>
                  {new Date(r.at).getTime() > now ? 'upcoming' : r.fired ? 'done' : 'missed'}
                </span>
                <button className="link-btn" onClick={() => { removeReminder(r.id); setReminders(loadReminders()) }}>Remove</button>
              </li>
            ))}
          </ul>
        </section>
      )}
    </main>
  )
}
