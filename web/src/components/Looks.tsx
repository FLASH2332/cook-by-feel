// "What it looks like": pictures and videos of an ingredient or utensil (Wikimedia Commons, YouTube), on tap.
import { useState } from 'react'
import type { Recipe } from '../types'
import { ReferenceView, type Kind } from './References'
import './Looks.css'

export function Looks({ recipe }: { recipe: Recipe }) {
  const [shown, setShown] = useState<{ q: string; kind: Kind } | null>(null)
  const [text, setText] = useState('')
  const names: [string, Kind][] = [...recipe.utensils.map((u): [string, Kind] => [u.name, 'utensil']),
    ...recipe.ingredients.filter((i) => i.category !== 'liquid' && i.category !== 'salt').map((i): [string, Kind] => [i.name, 'ingredient'])]

  return (
    <section className="looks" id="looks">
      <h2>What it looks like: pictures and videos</h2>
      <p className="muted">Tap an ingredient or utensil to see it, and a video of how it is used. Or type anything, like "how to use a pressure cooker".</p>
      <ul className="taplist">
        {names.map(([n, kind]) => <li key={`${kind}-${n}`}><button onClick={() => setShown({ q: n, kind })}>{n}</button></li>)}
      </ul>
      <form onSubmit={(e) => { e.preventDefault(); const q = text.replace(/^show me (an? )?/i, '').trim(); if (q) setShown({ q, kind: 'utensil' }) }}>
        <input value={text} onChange={(e) => setText(e.target.value)} placeholder="Show me a brass uruli" maxLength={60}
          aria-label="Show me a picture or video of" />
        <button className="btn btn-quiet">Show</button>
      </form>
      {shown && <ReferenceView key={`${shown.kind}-${shown.q}`} q={shown.q} kind={shown.kind}
        ready={recipe.references?.[shown.q.toLowerCase()]} />}
    </section>
  )
}
