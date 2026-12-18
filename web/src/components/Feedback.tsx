// After cooking: "How did it turn out?" Chips become PROPOSED adjustments; nothing changes until accepted.
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import type { Adjustment, Aspect, Recipe } from '../types'
import { describe, targets } from './personal'
import './Yours.css'

const PAIRS: [Adjustment['group'], [Aspect, string], [Aspect, string]][] = [
  ['sweetener', ['too_sweet', 'Too sweet'], ['not_sweet', 'Not sweet enough']],
  ['salt', ['too_salty', 'Too salty'], ['bland', 'Bland']],
  ['liquid', ['too_thick', 'Too thick'], ['too_thin', 'Too thin']],
  ['time', ['undercooked', 'Undercooked'], ['overcooked', 'Overcooked']],
]

export function CookFeedback({ recipe }: { recipe: Recipe }) {
  const [picked, setPicked] = useState<Partial<Record<Adjustment['group'], Aspect>>>({})
  const [text, setText] = useState('')
  const [sent, setSent] = useState<Adjustment[] | null>(null)
  const [error, setError] = useState('')
  // Only aspects this dish has something to change for (sweetener, salt, liquid, timed steps).
  const pairs = PAIRS.filter(([g]) => targets(recipe, g).length > 0)

  async function send() {
    setError('')
    try { setSent((await api.feedback(recipe.id, Object.values(picked) as Aspect[], text.trim())).proposals) }
    catch (e) { setError((e as Error).message) }
  }

  if (sent) return (
    <section className="feedback" aria-live="polite">
      <h2>Thank you</h2>
      {sent.length ? (<>
        <p>For next time, we suggest:</p>
        <ul className="fb-proposals">{sent.map((a) => <li key={a.id}><b>{describe(a)}</b> <span className="muted">· {a.reason}</span></li>)}</ul>
        <p className="muted">Nothing changes until you accept it on <Link to="/family">What I've learned</Link>. You can edit or reject it there.</p>
      </>) : <p className="muted">Saved. Nothing to change in the amounts{text ? '; your note is kept' : ''}.</p>}
    </section>
  )
  return (
    <section className="feedback">
      <h2>How did it turn out?</h2>
      <p className="muted">Tap what was off. We only suggest a change; you decide.</p>
      {pairs.map(([g, ...options]) => (
        <div key={g} className="fb-pair" role="group">
          {options.map(([aspect, label]) => (
            <button key={aspect} className="fb-chip" aria-pressed={picked[g] === aspect}
              onClick={() => setPicked({ ...picked, [g]: picked[g] === aspect ? undefined : aspect })}>{label}</button>
          ))}
        </div>
      ))}
      <label className="fb-text"><span>Anything else?</span>
        <textarea rows={2} maxLength={500} value={text} onChange={(e) => setText(e.target.value)} placeholder="It was just right!" />
      </label>
      {error && <p className="error" role="alert">{error}</p>}
      <button className="btn" disabled={!Object.values(picked).some(Boolean) && !text.trim()} onClick={send}>Send</button>
    </section>
  )
}

const STATUS: Record<Adjustment['status'], string> = {
  proposed: 'to check', accepted: 'in use', rejected: 'not used', expired: 'expired',
}

export function Learned() {
  const [items, setItems] = useState<Adjustment[] | null>(null)
  const [now, setNow] = useState(0)
  const [error, setError] = useState('')
  const reload = () => api.learned().then((x) => { setNow(Date.now()); setItems(x) }).catch((e: Error) => setError(e.message))
  useEffect(() => { reload() }, [])
  async function run(p: Promise<void>) {
    setError('')
    try { await p; await reload() } catch (e) { setError((e as Error).message) }
  }
  return (
    <section className="learned">
      <h2>Learned from your cooking</h2>
      <p className="muted">Suggestions from what you said after cooking. Each one changes only that recipe, at most ±30% in all,
        and stops after 90 days unless you accept it again.</p>
      {error && <p className="error" role="alert">{error}</p>}
      {items?.length === 0 && <p className="muted">Nothing yet. Tell us how a dish turned out at the end of Cook along.</p>}
      <ul className="measures">{items?.map((a) => <Adj key={a.id} a={a} now={now} run={run} />)}</ul>
    </section>
  )
}

function Adj({ a, now, run }: { a: Adjustment; now: number; run: (p: Promise<void>) => void }) {
  const [editing, setEditing] = useState(false)
  const [pct, setPct] = useState(String(a.pct))
  const days = Math.max(0, Math.ceil((Date.parse(a.expires_at) - now) / 86400000))
  return (
    <li className={`fm fm-${a.status === 'expired' ? 'rejected' : a.status}`}>
      <div className="andaaz-line">
        <span className="phrase">{a.recipe_title}</span>
        <span className="dots" aria-hidden />
        {editing ? (
          <form className="ml-edit" onSubmit={(e) => { e.preventDefault(); run(api.updateLearned(a.id, { pct: Number(pct) })); setEditing(false) }}>
            <input type="number" min="-30" max="30" step="1" value={pct} onChange={(e) => setPct(e.target.value)} aria-label="Change in percent" autoFocus />
            <button className="btn">Save</button>
          </form>
        ) : <span className="measure">{describe(a)}</span>}
      </div>
      <p className="m-meta">
        <span className={`chip ${a.status === 'accepted' ? 'chip-leaf' : a.status === 'proposed' ? '' : 'chip-plain'}`}>{STATUS[a.status]}</span>
        <span className="muted">{a.reason}{a.status === 'accepted' || a.status === 'proposed' ? ` · ${a.status === 'accepted' ? 'ends' : 'offer ends'} in ${days} days` : ''}</span>
      </p>
      <div className="m-actions">
        {a.status !== 'accepted' && <button className="btn" onClick={() => run(api.updateLearned(a.id, { status: 'accepted' }))}>{a.status === 'expired' ? 'Use again' : 'Accept'}</button>}
        {!editing && <button className="btn btn-quiet" onClick={() => setEditing(true)}>Edit %</button>}
        {a.status !== 'rejected' && <button className="btn btn-quiet" onClick={() => run(api.updateLearned(a.id, { status: 'rejected' }))}>{a.status === 'accepted' ? 'Stop' : 'Reject'}</button>}
      </div>
    </li>
  )
}
