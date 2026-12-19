// "Verified by Paati" badge: computed in code (lib/verified.ts). Tap to list which amounts.
import { useCallback, useRef, useState } from 'react'
import { useDismiss } from '../lib/useDismiss'
import { verifiedLabel, verifiedSummary, type VerifiedSummary } from '../lib/verified'
import type { Ingredient, Lang, Recipe } from '../types'

const names = (xs: Ingredient[]) => xs.map((i) => i.name).join(', ')

export function VerifiedBadge({ recipe, lang = 'en' }: { recipe: Recipe; lang?: Lang }) {
  const v = verifiedSummary(recipe)
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)
  useDismiss(open, useCallback(() => setOpen(false), []), box)
  const good = v.status === 'verified' || v.status === 'not_needed'
  return (
    <div className="verified" ref={box}>
      <button className={`verified-badge ${good ? 'is-good' : 'is-pending'}`} aria-expanded={open} onClick={() => setOpen(!open)}>
        <span aria-hidden>{good ? '✓' : 'ⓘ'}</span> <span lang={lang}>{verifiedLabel(v, lang)}</span>
      </button>
      {open && <Which v={v} />}
    </div>
  )
}

function Which({ v }: { v: VerifiedSummary }) {
  return (
    <div className="verified-list">
      {v.confirmed.length > 0 && <p><b>Confirmed by Paati:</b> {names(v.confirmed)}</p>}
      {v.pending.length > 0 && <p><b>Still estimated:</b> {names(v.pending)}</p>}
      {v.total === 0 && <p>No by-eye amounts needed her.</p>}
      <p className="muted">Worked out by code from the recipe data, not by a model.</p>
    </div>
  )
}
