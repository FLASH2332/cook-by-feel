// Recipe export: JSON-LD for recipe apps, text to copy or share, and a clean print sheet.
// Mounting it also records the recipe as recently viewed (for the Planner).
import { useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { download, ingredientLine, toJsonLd, toText } from '../lib/export'
import type { Recipe } from '../types'
import { creditLine } from '../lib/credits'
import { cookAlongUrl, qrMatrix, qrSvgPath } from '../lib/qr'
import { CardPreview } from './CardPreview'
import { remember } from './recent'
import './ExportMenu.css'

const slug = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '')

export function ExportMenu({ id, recipe: r }: { id: string; recipe: Recipe }) {
  const [done, setDone] = useState('')
  const [card, setCard] = useState(false)
  const box = useRef<HTMLDetailsElement>(null)
  useEffect(() => remember({ id, title: r.title }), [id, r.title])

  // A details element stays open until told otherwise: close it on a tap outside or Esc.
  useEffect(() => {
    const shut = () => { if (box.current) box.current.open = false }
    const away = (e: Event) => { if (box.current?.open && !box.current.contains(e.target as Node)) shut() }
    const esc = (e: KeyboardEvent) => { if (e.key === 'Escape') shut() }
    document.addEventListener('pointerdown', away); document.addEventListener('keydown', esc)
    return () => { document.removeEventListener('pointerdown', away); document.removeEventListener('keydown', esc) }
  }, [])

  const text = toText(r)
  const copy = () => navigator.clipboard.writeText(text).then(() => setDone('Copied'), () => setDone('Could not copy'))
  const qr = qrSvgPath(qrMatrix(cookAlongUrl(id)))
  const share = () => navigator.share({ title: r.title, text }).catch(() => {})

  return (
    <details className="export-menu" ref={box}>
      <summary className="btn btn-quiet">Export</summary>
      <div className="export-items">
        <button className="link-btn" onClick={() =>
          download(`${slug(r.title)}.recipe.json`, JSON.stringify(toJsonLd(r), null, 2), 'application/ld+json')}>
          Recipe app file <small>schema.org JSON-LD: Mealie, Tandoor and others</small></button>
        <button className="link-btn" aria-expanded={card} onClick={() => setCard(!card)}>
          Share as card (WhatsApp) <small>a picture with a QR to cook along</small></button>
        {card && <CardPreview id={id} recipe={r} />}
        <button className="link-btn" onClick={copy}>Copy as text <small>Markdown, for notes or WhatsApp</small></button>
        {'share' in navigator && <button className="link-btn" onClick={share}>Share… <small>your phone's share sheet</small></button>}
        <button className="link-btn" onClick={() => window.print()}>Print <small>one clean page</small></button>
        {done && <p className="muted" role="status">{done}</p>}
      </div>
      {createPortal(
        <article className="print-sheet">
          <h1>{r.title}</h1>
          <figure className="print-qr">
            <svg viewBox={`0 0 ${qr.size} ${qr.size}`} shapeRendering="crispEdges" role="img" aria-label="QR code: cook along">
              <rect width={qr.size} height={qr.size} fill="#fff" /><path d={qr.d} fill="#000" />
            </svg>
            <figcaption>Scan to cook along with Paati's video</figcaption>
          </figure>
          <p>Serves {r.servings}. Written down by Andaaz. “Estimated” amounts are worked out from the by-eye phrases.</p>
          <p className="print-credit">{creditLine(r)}</p>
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
