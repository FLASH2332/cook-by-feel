// Cook together: several dishes on one timeline for a crew, with a lane per helper and per-helper links.
// The form lives in the URL, so "?helper=Name" links recompute the same plan on the helper's phone.
import { useEffect, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { api } from '../api'
import type { CrewMember, TogetherItem, TogetherPlan } from '../types'
import './Together.css'

const MIN = 60000
const hm = (iso: string) => new Date(iso).toLocaleTimeString(undefined, { hour: 'numeric', minute: '2-digit' })

export default function Together() {
  const { id = '' } = useParams()
  const [params, setParams] = useSearchParams()
  const helper = params.get('helper')
  const [title, setTitle] = useState('')
  const [crew, setCrew] = useState<CrewMember[]>(() => {
    const names = params.getAll('crew'), beginners = params.getAll('new')
    return names.length ? names.map((name) => ({ name, beginner: beginners.includes(name) })) : [{ name: 'You' }]
  })
  const [date, setDate] = useState(params.get('serve')?.slice(0, 10) ?? '2027-01-15')
  const [time, setTime] = useState(params.get('serve')?.slice(11, 16) ?? '08:00')
  const [people, setPeople] = useState(params.get('people') ?? '')
  const [withIds, setWithIds] = useState(params.getAll('with'))
  const [other, setOther] = useState('')
  const [plan, setPlan] = useState<TogetherPlan | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [copied, setCopied] = useState('')

  useEffect(() => { api.getRecipe(id).then((s) => setTitle(s.recipe?.title ?? '')).catch(() => {}) }, [id])

  // Recompute whenever the plan inputs in the URL change (not when only ?helper changes).
  const inputs = new URLSearchParams(params)
  inputs.delete('helper')
  const key = inputs.toString()
  useEffect(() => {
    const q = new URLSearchParams(key)
    if (!q.get('serve')) return
    const beginners = q.getAll('new')
    api.together(id, {
      serveAt: new Date(q.get('serve')!).toISOString(),
      crew: q.getAll('crew').map((name) => ({ name, beginner: beginners.includes(name) })),
      recipeIds: q.getAll('with'), servings: Number(q.get('people')) || undefined,
    }).then((p) => { setPlan(p); setError(null) }).catch((e: Error) => { setPlan(null); setError(e.message) })
  }, [id, key])

  function make(e: React.FormEvent) {
    e.preventDefault()
    const q = new URLSearchParams({ serve: `${date}T${time}` })
    for (const h of crew) { q.append('crew', h.name.trim()); if (h.beginner) q.append('new', h.name.trim()) }
    for (const w of withIds) q.append('with', w)
    if (people) q.set('people', people)
    setParams(q)
  }
  const edit = (n: number, change: Partial<CrewMember>) => setCrew(crew.map((h, k) => (k === n ? { ...h, ...change } : h)))
  function addOther() {
    const rid = other.match(/recipe\/([^/?#]+)/)?.[1] ?? other.trim()
    if (rid && rid !== id && !withIds.includes(rid)) setWithIds([...withIds, rid])
    setOther('')
  }

  const helperLink = (name: string) => `${location.href.split('#')[0]}#/recipe/${id}/together?${key}&helper=${encodeURIComponent(name)}`
  async function share(name: string) {
    const url = helperLink(name)
    if (navigator.share) return navigator.share({ title: `${name}'s cooking tasks`, url }).catch(() => {})
    await navigator.clipboard.writeText(url)
    setCopied(name)
  }

  if (helper) {
    const mine = plan?.perHelper[helper]
    return (
      <main className="together">
        <p className="muted">{title}</p>
        <h1>{helper}'s tasks</h1>
        {error && <p className="error" role="alert">{error}</p>}
        {plan && !mine && <p className="error">No one called {helper} is in this plan.</p>}
        {plan && mine && (<>
          <p className="tg-summary">Food on the table at <b>{hm(plan.dishes.map((d) => d.ready_at).sort().at(-1)!)}</b>. You start at <b>{mine[0] ? hm(mine[0].start_at) : '–'}</b>.</p>
          <Tasks items={mine} dishes={plan.dishes.map((d) => d.id)} big />
        </>)}
        <p><Link to={`/recipe/${id}/together?${key}`}>See the whole plan</Link></p>
      </main>
    )
  }

  const order = plan?.dishes.map((d) => d.id) ?? []
  return (
    <main className="together">
      <p><Link to={`/recipe/${id}`}>Back to the recipe</Link></p>
      <h1>Cook together</h1>
      <p className="muted">Every dish ready at serving time. Waiting steps (pressure cooking, soaking) run while hands do the next dish;
        nobody does two hands-on steps at once.</p>

      <form className="tg-form" onSubmit={make}>
        <fieldset className="tg-crew">
          <legend>Who is cooking</legend>
          {crew.map((h, n) => (
            <div key={n} className="tg-person">
              <input value={h.name} maxLength={30} required aria-label={`Helper ${n + 1} name`}
                onChange={(e) => edit(n, { name: e.target.value })} />
              <label className="tg-new"><input type="checkbox" checked={!!h.beginner} onChange={(e) => edit(n, { beginner: e.target.checked })} />beginner</label>
              <button type="button" className="tg-remove" disabled={crew.length === 1} aria-label={`Remove ${h.name}`}
                onClick={() => setCrew(crew.filter((_, k) => k !== n))}>×</button>
            </div>
          ))}
          {crew.length < 8 && <button type="button" className="link-btn" onClick={() => setCrew([...crew, { name: `Helper ${crew.length + 1}` }])}>+ Add a helper</button>}
          <p className="muted tg-hint">Beginners only get steps without a safety warning.</p>
        </fieldset>
        <label><span>Serve on</span><input type="date" value={date} onChange={(e) => setDate(e.target.value)} required /></label>
        <label><span>at</span><input type="time" value={time} onChange={(e) => setTime(e.target.value)} required /></label>
        <label><span>People</span><input type="number" min={1} max={500} value={people} placeholder="as in video" onChange={(e) => setPeople(e.target.value)} /></label>
        <div className="tg-wide tg-other">
          <span>Also cook another recipe</span>
          <div><input value={other} placeholder="Paste its link" onChange={(e) => setOther(e.target.value)} />
            <button type="button" className="btn btn-quiet" onClick={addOther} disabled={!other.trim()}>Add</button></div>
          {withIds.map((w) => <button type="button" key={w} className="chip chip-plain" onClick={() => setWithIds(withIds.filter((x) => x !== w))}>{w} ×</button>)}
        </div>
        <button className="btn tg-wide">Make the plan</button>
      </form>
      {error && <p className="error" role="alert">{error}</p>}

      {plan && (<>
        {plan.notices.map((n) => <p key={n} className="note">{n}</p>)}
        <p className="tg-summary">Start at <b>{hm(plan.start_at)}</b>.</p>
        <ul className="tg-dishes">
          {plan.dishes.map((d, n) => <li key={d.id} className={`dish-c${n % 4}`}>{d.title} <b>ready {hm(d.ready_at)}</b></li>)}
        </ul>
        <Lanes plan={plan} order={order} />
        <h2>Each person's tasks</h2>
        {Object.entries(plan.perHelper).map(([name, items]) => (
          <section key={name} className="tg-person-tasks">
            <div className="tg-person-head">
              <h3>{name}</h3>
              <button className="btn btn-quiet" onClick={() => share(name)}>{copied === name ? 'Link copied' : 'Send their list'}</button>
            </div>
            {items.length ? <Tasks items={items} dishes={order} /> : <p className="muted">Nothing to do: maybe set the table.</p>}
          </section>
        ))}
      </>)}
    </main>
  )
}

// One vertical lane per helper; time runs down. Waiting steps are hatched strips beside the hands-on blocks.
function Lanes({ plan, order }: { plan: TogetherPlan; order: string[] }) {
  const t0 = new Date(plan.start_at).getTime()
  const end = Math.max(...plan.timeline.map((p) => new Date(p.end_at).getTime()))
  const PX = Math.min(5, Math.max(2, 560 / ((end - t0) / MIN))) // per minute: lanes about one screen tall
  const hours: number[] = []
  for (let h = Math.ceil(t0 / 3600000) * 3600000; h <= end; h += 3600000) hours.push(h)
  const y = (iso: string | number) => ((new Date(iso).getTime() - t0) / MIN) * PX
  const names = Object.keys(plan.perHelper)
  return (
    <div className="tg-lanes" style={{ '--lanes': names.length } as React.CSSProperties}>
      <div className="tg-lane-names">{names.map((n) => <span key={n}>{n}</span>)}</div>
      <div className="tg-grid" style={{ height: y(end) + 4 }}>
        {hours.map((h) => <div key={h} className="tg-hour" style={{ top: y(h) }}><span>{hm(new Date(h).toISOString())}</span></div>)}
        {names.map((n) => (
          <div key={n} className="tg-lane" aria-label={`${n}'s lane`}>
            {plan.perHelper[n].map((p) => (
              <div key={`${p.dish_id}${p.step_id}`} className={`tg-block dish-c${order.indexOf(p.dish_id) % 4}${p.passive ? ' is-passive' : ''}`}
                style={{ top: y(p.start_at), height: Math.max(p.minutes * PX, 18) }} title={`${hm(p.start_at)} ${p.dish}: ${p.label}`}>
                {!p.passive && p.minutes * PX >= 30 && <span>{p.label}</span>}
              </div>
            ))}
          </div>
        ))}
      </div>
    </div>
  )
}

function Tasks({ items, dishes, big }: { items: TogetherItem[]; dishes: string[]; big?: boolean }) {
  return (
    <ol className={`tg-tasks${big ? ' is-big' : ''}`}>
      {items.map((p) => (
        <li key={`${p.dish_id}${p.step_id}`}>
          <time dateTime={p.start_at}>{hm(p.start_at)}–{hm(p.end_at)}</time>
          <p><span className={`chip dish-chip dish-c${dishes.indexOf(p.dish_id) % 4}`}>{p.dish}</span>
            {p.passive && <span className="chip chip-plain">waiting, hands free</span>} {p.label}</p>
        </li>
      ))}
    </ol>
  )
}
