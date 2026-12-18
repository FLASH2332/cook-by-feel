// Recipe export: JSON-LD for recipe apps, text to copy or share, and a clean print sheet.
// Mounting it also records the recipe as recently viewed (for the Planner).
import { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import { download, ingredientLine, toJsonLd, toText } from '../lib/export'
import type { Recipe } from '../types'
import { remember } from './recent'
import './ExportMenu.css'

const slug = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '')

export function ExportMenu({ id, recipe: r }: { id: string; recipe: Recipe }) {
  const [done, setDone] = useState('')
  useEffect(() => remember({ id, title: r.title }), [id, r.title])

  const text = toText(r)
  const copy = () => navigator.clipboard.writeText(text).then(() => setDone('Copied'), () => setDone('Could not copy'))
  const share = () => navigator.share({ title: r.title, text }).catch(() => {})

  return (
    <details className="export-menu">
      <summary className="btn btn-quiet">Export</summary>
      <div className="export-items">
        <button className="link-btn" onClick={() =>
          download(`${slug(r.title)}.recipe.json`, JSON.stringify(toJsonLd(r), null, 2), 'application/ld+json')}>
          Recipe app file <small>schema.org JSON-LD: Mealie, Tandoor and others</small></button>
        <button className="link-btn" onClick={copy}>Copy as text <small>Markdown, for notes or WhatsApp</small></button>
        {'share' in navigator && <button className="link-btn" onClick={share}>Share… <small>your phone's share sheet</small></button>}
        <button className="link-btn" onClick={() => window.print()}>Print <small>one clean page</small></button>
        {done && <p className="muted" role="status">{done}</p>}
      </div>
      {createPortal(
        <article className="print-sheet">
          <h1>{r.title}</h1>
          <p>Serves {r.servings}. Cooked by eye by Paati, written down by Andaaz. “Estimated” amounts are worked out from her by-eye phrases.</p>
          <h2>Ingredients</h2>
          <ul>{r.ingredients.map((i) => <li key={i.id}>{ingredientLine(i)}</li>)}</ul>
          <h2>Steps</h2>
          <ol>{r.steps.map((s) => (
            <li key={s.id}>{s.text_en}{s.cues.length > 0 && <em> — {s.cues.map((c) => c.text_en).join('; ')}</em>}</li>
          ))}</ol>
          {r.allergens.length > 0 && <p><b>Contains:</b> {r.allergens.map((a) => a.allergen).join(', ')}</p>}
        </article>, document.body)}
    </details>
  )
}
