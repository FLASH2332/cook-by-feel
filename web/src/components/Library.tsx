// "Our recipes": the family's library, newest first, plus the way into "What can I cook?".
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import type { LibraryItem } from '../types'
import './Library.css'

const STATUS: Record<string, string> = {
  READY: 'ready', ASKING: 'asking Paati', PROCESSING: 'being written', UPLOADING: 'uploading', LIVE: 'recording', FAILED: 'failed',
}

export function Library() {
  const [items, setItems] = useState<LibraryItem[] | null>(null)
  useEffect(() => { api.recipes().then(setItems).catch(() => setItems([])) }, [])
  if (!items) return null
  return (
    <section className="library">
      <div className="library-head">
        <h2>Our recipes</h2>
        <Link className="btn btn-quiet" to="/pantry">What can I cook?</Link>
      </div>
      {items.length === 0 && <p className="muted">No recipes yet. Upload a video to start the family's book.</p>}
      <ul>
        {items.map((r) => (
          <li key={r.id}>
            <Link to={`/recipe/${r.id}`}>
              <strong>{r.title ?? 'Untitled recipe'}</strong>
              <span className="muted">
                {r.servings ? `serves ${r.servings} · ` : ''}{new Date(r.created_at).toLocaleDateString()}
                {r.demo ? ' · demo' : ''}
              </span>
              <span className={`library-status s-${r.status.toLowerCase()}`}>{STATUS[r.status] ?? r.status}</span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  )
}
