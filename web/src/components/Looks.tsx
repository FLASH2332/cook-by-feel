// "What it looks like": free-licensed pictures of an ingredient or utensil from Wikimedia Commons, on tap.
import { useState } from 'react'
import { api } from '../api'
import type { Recipe, Reference } from '../types'
import { AiLabel } from './AiLabel'
import './Looks.css'

type Kind = 'ingredient' | 'utensil'

export function Looks({ recipe }: { recipe: Recipe }) {
  const [shown, setShown] = useState<{ q: string; refs: Reference[] | null; error?: string } | null>(null)
  const [text, setText] = useState('')
  const names: [string, Kind][] = [...recipe.utensils.map((u): [string, Kind] => [u.name, 'utensil']),
    ...recipe.ingredients.filter((i) => i.category !== 'liquid' && i.category !== 'salt').map((i): [string, Kind] => [i.name, 'ingredient'])]

  async function show(q: string, kind: Kind) {
    const ready = recipe.references?.[q.toLowerCase()]
    if (ready) return setShown({ q, refs: ready })
    setShown({ q, refs: null })
    try { setShown({ q, refs: await api.references(q, kind) }) }
    catch (e) { setShown({ q, refs: [], error: (e as Error).message }) }
  }

  return (
    <section className="looks">
      <h2>What it looks like</h2>
      <ul className="taplist">
        {names.map(([n, kind]) => <li key={`${kind}-${n}`}><button onClick={() => show(n, kind)}>{n}</button></li>)}
      </ul>
      <form onSubmit={(e) => { e.preventDefault(); const q = text.replace(/^show me (an? )?/i, '').trim(); if (q) show(q, 'utensil') }}>
        <input value={text} onChange={(e) => setText(e.target.value)} placeholder="Show me a brass uruli" maxLength={60}
          aria-label="Show me a picture of" />
        <button className="btn btn-quiet">Show</button>
      </form>
      {shown && (
        <div className="looks-result" aria-live="polite">
          {shown.refs === null ? <p className="muted">Looking for {shown.q}…</p>
            : shown.error ? <p className="error">{shown.error}</p>
            : !shown.refs.length ? <p className="muted">No pictures of “{shown.q}” on Wikimedia Commons.</p>
            : shown.refs.slice(0, 3).map((r) => (
              <figure key={r.url}>
                <img src={r.thumb} alt={r.title} loading="lazy" />
                <figcaption><a href={r.url} target="_blank" rel="noreferrer">{r.title}</a> · {r.author} · {r.license} <AiLabel kind="reference" source="Wikimedia Commons" /></figcaption>
              </figure>
            ))}
          <p className="muted">Pictures from Wikimedia Commons, to show what the thing is; not Paati's own.</p>
        </div>
      )}
    </section>
  )
}
