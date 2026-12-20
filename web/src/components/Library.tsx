// "Our recipes": the family's library, newest first, plus the way into "What can I cook?".
import { useEffect, useState, useSyncExternalStore } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { uploads } from '../lib/uploads'
import { verifiedLabel, verifiedSummary, type VerifiedSummary } from '../lib/verified'
import type { LibraryItem } from '../types'
import './Library.css'

const STATUS: Record<string, string> = {
  READY: 'ready', ASKING: 'has questions', PROCESSING: 'being written', UPLOADING: 'uploading', LIVE: 'recording', FAILED: 'failed',
}

// Derived client-side from the recipe itself (the library list has no amounts).
function VerifiedChip({ id }: { id: string }) {
  const [v, setV] = useState<VerifiedSummary | null>(null)
  useEffect(() => { api.getRecipe(id).then((s) => s.recipe && setV(verifiedSummary(s.recipe))).catch(() => {}) }, [id])
  if (!v) return null
  return <span className={`chip ${v.status === 'verified' || v.status === 'not_needed' ? 'chip-leaf' : 'chip-plain'}`}>{verifiedLabel(v, 'en')}</span>
}

export function useLibrary() {
  const [items, setItems] = useState<LibraryItem[] | null>(null)
  const phase = useSyncExternalStore(uploads.subscribe, uploads.get).phase // sent, being read, done: look again
  useEffect(() => {
    // Refresh while a video is being read (a stuck UPLOADING row only counts if this browser is sending it).
    let timer: ReturnType<typeof setTimeout>, stop = false
    const load = () => api.recipes().then((list) => {
      if (stop) return
      setItems(list)
      const mine = uploads.reading()
      if (list.some((r) => r.status === 'PROCESSING' || (r.status === 'UPLOADING' && mine.includes(r.id)))) timer = setTimeout(load, 4000)
    }).catch(() => !stop && setItems((x) => x ?? []))
    void load()
    return () => { stop = true; clearTimeout(timer) }
  }, [phase])
  return items
}

/** The family's recipes. With `limit` it shows the newest few and a link to the rest. */
export function Library({ items, limit, title = 'Our recipes' }: { items: LibraryItem[] | null; limit?: number; title?: string }) {
  if (!items) return null
  const shown = limit ? items.slice(0, limit) : items
  return (
    <section className="library">
      <div className="library-head">
        <h2>{title}</h2>
        {limit && items.length > limit
          ? <Link className="library-more" to="/recipes">See all {items.length}</Link>
          : <Link className="btn btn-quiet" to="/pantry">What can I cook?</Link>}
      </div>
      {items.length === 0 && <p className="muted">No recipes yet. Upload a video to start the family's book.</p>}
      <ul>
        {shown.map((r) => (
          <li key={r.id}>
            <Link to={`/recipe/${r.id}`}>
              <strong>{r.title ?? 'Untitled recipe'}</strong>
              <span className="muted">
                {r.servings ? `serves ${r.servings} · ` : ''}{new Date(r.created_at).toLocaleDateString()}
                {r.demo ? ' · Try this one' : ''}
              </span>
              {r.status === 'READY' && <VerifiedChip id={r.id} />}
              <span className={`library-status s-${r.status.toLowerCase()}`}>{STATUS[r.status] ?? r.status}</span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  )
}
