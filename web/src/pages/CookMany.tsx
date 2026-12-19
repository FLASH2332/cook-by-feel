// Cook several recipes at once: pick 2 to 5 ready recipes, say how many burners and pressure cookers you have and when,
// and see one interleaved plan for one cook (what to do while another dish waits). "Cook it" opens the cook-along.
import { useEffect, useMemo, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { api } from '../api'
import { DISH_COLORS } from '../lib/cookMany'
import { fmt } from '../lib/together'
import { loadSetup, planCookMany, saveRun, saveSetup, type ManyPlan } from '../services/multicook'
import type { LibraryItem } from '../types'
import './CookMany.css'

const MAX = 5
const clock = (iso: string) => new Date(iso).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
const localInput = (d: Date) => new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16)

export default function CookMany() {
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const [items, setItems] = useState<LibraryItem[] | null>(null)
  const [picked, setPicked] = useState<Record<string, number>>({})   // id -> servings
  const [setup, setSetup] = useState(loadSetup)
  const [startNow, setStartNow] = useState(true)
  const [readyBy, setReadyBy] = useState(() => localInput(new Date(Date.now() + 3 * 3600000)))
  const [plan, setPlan] = useState<ManyPlan | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    api.recipes().then((all) => {
      const ready = all.filter((x) => x.status === 'READY')
      setItems(ready)
      const first = params.get('with')
      if (first && ready.some((x) => x.id === first)) setPicked({ [first]: ready.find((x) => x.id === first)!.servings ?? 4 })
    }).catch((e: Error) => setError(e.message))
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const ids = Object.keys(picked)
  const request = (now = startNow) => ({
    recipes: ids.map((id) => ({ id, servings: picked[id] })), equipment: setup,
    ...(now ? { startNow: true } : { readyBy: new Date(readyBy).toISOString() }),
  })
  const colour = useMemo(() => Object.fromEntries((plan?.dishes ?? []).map((d, n) => [d.id, DISH_COLORS[n % DISH_COLORS.length]])), [plan])

  function toggle(x: LibraryItem) {
    setPlan(null)
    setPicked((p) => {
      if (x.id in p) { const { [x.id]: _, ...rest } = p; return rest }
      return Object.keys(p).length >= MAX ? p : { ...p, [x.id]: x.servings ?? 4 }
    })
  }
  async function make(now = startNow) {
    setBusy(true); setError('')
    try { saveSetup(setup); const p = await planCookMany(request(now)); setPlan(p); return p }
    catch (e) { setError((e as Error).message); return null }
    finally { setBusy(false) }
  }
  async function cook() {
    // "Start now" plans again so the times begin at this moment.
    const p = plan?.mode === 'now' ? await make(true) : plan
    if (!p) return
    saveRun({ id: `many-${Date.now().toString(36)}`, plan: p })
    navigate('/cook-many/run')
  }

  return (
    <main className="mc">
      <h1>Cook several dishes at once</h1>
      <p className="muted">Pick two to five recipes. One cook, one kitchen: while one dish cooks by itself, you start the next.</p>
      {error && <p className="error" role="alert">{error}</p>}
      {!items ? <p>Loading your recipes…</p> : items.length < 2 ? (
        <p className="note">You need at least two ready recipes. <Link to="/upload">Upload a cooking video</Link>{api.demo ? '' : ' and come back when it is ready'}.</p>
      ) : (
        <ul className="mc-list" aria-label="Recipes">
          {items.map((x) => (
            <li key={x.id} className={x.id in picked ? 'is-on' : ''}>
              <label className="mc-pick">
                <input type="checkbox" checked={x.id in picked} onChange={() => toggle(x)}
                  disabled={!(x.id in picked) && ids.length >= MAX} />
                {x.title ?? 'Untitled recipe'}
              </label>
              {x.id in picked && (
                <label className="mc-serv">Servings
                  <input type="number" min={1} max={500} value={picked[x.id]} aria-label={`Servings for ${x.title}`}
                    onChange={(e) => { setPlan(null); setPicked({ ...picked, [x.id]: Math.max(1, Math.round(Number(e.target.value)) || 1) }) }} />
                </label>
              )}
            </li>
          ))}
        </ul>
      )}

      <div className="mc-setup">
        <label>Burners
          <input type="number" min={1} max={10} value={setup.burners} onChange={(e) => { setPlan(null); setSetup({ ...setup, burners: Math.min(10, Math.max(1, Number(e.target.value) || 1)) }) }} /></label>
        <label>Pressure cookers
          <input type="number" min={1} max={10} value={setup.cookers} onChange={(e) => { setPlan(null); setSetup({ ...setup, cookers: Math.min(10, Math.max(1, Number(e.target.value) || 1)) }) }} /></label>
        <fieldset className="mc-when">
          <legend>When</legend>
          <label><input type="radio" name="when" checked={startNow} onChange={() => { setPlan(null); setStartNow(true) }} /> Start now</label>
          <label><input type="radio" name="when" checked={!startNow} onChange={() => { setPlan(null); setStartNow(false) }} /> Ready by</label>
          {!startNow && <input type="datetime-local" value={readyBy} aria-label="Ready by" onChange={(e) => { setPlan(null); setReadyBy(e.target.value) }} />}
        </fieldset>
      </div>

      <button className="btn-primary" disabled={ids.length < 2 || busy || (!startNow && !readyBy)} onClick={() => void make()}>
        {busy ? 'Planning…' : 'Plan it'}
      </button>
      {ids.length < 2 && <p className="muted">Pick at least two recipes.</p>}

      {plan && (
        <section aria-label="The plan">
          <p className="mc-sum">
            All done in <b>{fmt(plan.total_min)}</b>{plan.saved_min > 0 && <> instead of {fmt(plan.one_by_one_min)} one by one: <b>{fmt(plan.saved_min)} saved</b></>}.
            {' '}{plan.mode === 'ready_by' ? <>Start at <b>{clock(plan.start_at)}</b>, ready at {clock(plan.serve_at)}.</> : <>Ready around <b>{clock(plan.serve_at)}</b>.</>}
          </p>
          {api.demo && <p className="note">Demo plan, computed in your browser.</p>}
          {plan.warnings.map((w) => <p key={w} className="note" role="status">{w}</p>)}
          {plan.notices.filter((n) => !n.startsWith('Demo')).map((n) => <p key={n} className="note">{n}</p>)}
          {!plan.feasible && (
            <p><button className="btn" onClick={() => { setStartNow(true); void make(true) }}>Start now instead (ready at {clock(plan.start_now_ready_at)})</button></p>
          )}
          {plan.prep_notes.length > 0 && <><h2>Do ahead</h2><ul>{plan.prep_notes.map((n) => <li key={n}>{n}</li>)}</ul></>}
          <h2>The order</h2>
          <ol className="mc-tl">
            {[...plan.timeline].sort((a, b) => a.start_at.localeCompare(b.start_at) || a.end_at.localeCompare(b.end_at)).map((it) => (
              <li key={it.id} className={it.passive ? 'is-wait' : ''} style={{ ['--dish' as string]: colour[it.dish_id] }}>
                <time dateTime={it.start_at}>{clock(it.start_at)}</time>
                <span>
                  {(it.batch ?? [{ dish: it.dish }]).map((b) => <span key={b.dish} className="mc-dish" style={{ ['--dish' as string]: colour[(b as { dish_id?: string }).dish_id ?? it.dish_id] }}>{b.dish}</span>)}
                  {it.what.slice(0, 1).toUpperCase() + it.what.slice(1)}{it.passive ? ' · cooks by itself' : ` · ${fmt(it.minutes)}`}
                </span>
              </li>
            ))}
          </ol>
          <button className="btn-primary" onClick={() => void cook()} disabled={busy}>Cook it</button>
        </section>
      )}
    </main>
  )
}
