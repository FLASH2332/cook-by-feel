import { useEffect, useState } from 'react'
import { api } from '../api'
import { Learned } from '../components/Feedback'
import type { FamilyMeasure } from '../types'
import './Family.css'

const STATUS: Record<FamilyMeasure['status'], string> = { proposed: 'to check', accepted: 'in use', rejected: 'not used' }

export default function Family() {
  const [items, setItems] = useState<FamilyMeasure[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [name, setName] = useState('')
  const [ml, setMl] = useState('')

  const reload = () => api.family().then(setItems).catch((e: Error) => setError(e.message))
  useEffect(() => { reload() }, [])

  async function run(p: Promise<void>) {
    setError(null)
    try { await p; await reload() } catch (e) { setError((e as Error).message) }
  }

  return (
    <main className="family">
      <h1>What I've learned</h1>
      <p className="lede">Your family's own measures. Once you accept one, every recipe uses it in place of a guess.</p>
      {error && <p className="error" role="alert">{error}</p>}

      <ul className="measures">
        {items?.map((m) => <Measure key={m.name} m={m} run={run} />)}
      </ul>
      {items?.length === 0 && <p className="muted">Nothing yet. Add your first measure below.</p>}

      <form className="add-measure" onSubmit={(e) => { e.preventDefault(); run(api.proposeFamily(name.trim(), Number(ml))); setName(''); setMl('') }}>
        <h2>Add a measure</h2>
        <p className="muted">For example: our katori holds 150 ml.</p>
        <div className="am-row">
          <label><span>Our</span><input value={name} onChange={(e) => setName(e.target.value)} placeholder="katori" required /></label>
          <label><span>holds (ml)</span><input type="number" inputMode="decimal" min="1" value={ml} onChange={(e) => setMl(e.target.value)} placeholder="150" required /></label>
        </div>
        <button className="btn">Add the measure</button>
      </form>
      <Learned />
    </main>
  )
}

function Measure({ m, run }: { m: FamilyMeasure; run: (p: Promise<void>) => void }) {
  const [editing, setEditing] = useState(false)
  const [ml, setMl] = useState(String(m.ml))
  return (
    <li className={`fm fm-${m.status}`}>
      <div className="andaaz-line">
        <span className="phrase" lang="ta">{m.name}</span>
        <span className="dots" aria-hidden />
        {editing ? (
          <form className="ml-edit" onSubmit={(e) => { e.preventDefault(); run(api.updateFamily(m.name, { ml: Number(ml) })); setEditing(false) }}>
            <input type="number" inputMode="decimal" min="1" value={ml} onChange={(e) => setMl(e.target.value)} aria-label={`${m.name} in ml`} autoFocus />
            <button className="btn">Save</button>
          </form>
        ) : <span className="measure">{m.ml} ml</span>}
      </div>
      <p className="m-meta"><span className={`chip ${m.status === 'accepted' ? 'chip-leaf' : m.status === 'rejected' ? 'chip-plain' : ''}`}>{STATUS[m.status]}</span>
        <span className="muted">from {m.source}</span></p>
      <div className="m-actions">
        {m.status !== 'accepted' && <button className="btn" onClick={() => run(api.updateFamily(m.name, { status: 'accepted' }))}>Accept</button>}
        {!editing && <button className="btn btn-quiet" onClick={() => setEditing(true)}>Edit ml</button>}
        {m.status !== 'rejected' && <button className="btn btn-quiet" onClick={() => run(api.updateFamily(m.name, { status: 'rejected' }))}>Reject</button>}
      </div>
    </li>
  )
}
