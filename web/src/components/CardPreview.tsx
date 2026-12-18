// The WhatsApp recipe card: drawn on a canvas here in the browser, shown as a picture, shared or downloaded as a PNG.
import { useEffect, useState } from 'react'
import { cardContent, CARD_H, CARD_W, canvasMeasure, drawCard, layoutCard, loadCardFonts, loadImage, qrSide } from '../lib/card'
import { cookAlongUrl, qrMatrix } from '../lib/qr'
import type { Lang, Recipe } from '../types'
import { savedLang } from './format'

const LANGS: [Lang, string][] = [['en', 'English'], ['hi', 'हिन्दी'], ['ta', 'தமிழ்']]
const slug = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '')

export async function renderCard(r: Recipe, id: string, lang: Lang): Promise<Blob> {
  const c = cardContent(r, lang, cookAlongUrl(id))
  const canvas = document.createElement('canvas')
  canvas.width = CARD_W
  canvas.height = CARD_H
  const ctx = canvas.getContext('2d')!
  await loadCardFonts([c.title, ...c.steps, ...c.ingredients.map((i) => i.name), c.credit])
  const image = c.imageUrl ? await loadImage(c.imageUrl) : null
  const matrix = qrMatrix(c.url)
  drawCard(ctx, layoutCard(c, canvasMeasure(ctx), qrSide(matrix.length), image !== null), image, matrix)
  return new Promise((ok, no) => canvas.toBlob((b) => (b ? ok(b) : no(new Error('The card could not be drawn'))), 'image/png'))
}

export function CardPreview({ id, recipe: r }: { id: string; recipe: Recipe }) {
  const [lang, setLang] = useState<Lang>(savedLang)
  const [png, setPng] = useState<{ blob: Blob; url: string } | null>(null)
  const [error, setError] = useState('')
  const [done, setDone] = useState('')

  useEffect(() => {
    let url = '', stale = false
    setPng(null); setError(''); setDone('')
    renderCard(r, id, lang).then((blob) => {
      if (!stale) { url = URL.createObjectURL(blob); setPng({ blob, url }) }
    }, (e: Error) => !stale && setError(e.message))
    return () => { stale = true; if (url) URL.revokeObjectURL(url) }
  }, [r, id, lang])

  const name = `${slug(r.title)}-card.png`
  const file = png && new File([png.blob], name, { type: 'image/png' })
  const canShareFile = !!file && typeof navigator.canShare === 'function' && navigator.canShare({ files: [file] })
  const text = `${r.title}: ${cookAlongUrl(id)}`
  const download = () => { const a = document.createElement('a'); a.href = png!.url; a.download = name; a.click() }
  const share = () => navigator.share({ files: [file!], title: r.title, text }).catch((e: Error) => e.name !== 'AbortError' && setDone('Could not share'))

  return (
    <div className="card-preview">
      <div className="lang-toggle" role="group" aria-label="Card language">
        {LANGS.map(([l, label]) => <button key={l} lang={l} aria-pressed={lang === l} onClick={() => setLang(l)}>{label}</button>)}
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {!png && !error && <p className="muted">Drawing the card…</p>}
      {png && <img src={png.url} alt={`Recipe card for ${r.title}`} width={CARD_W} height={CARD_H} />}
      {png && (
        <div className="card-actions">
          {canShareFile && <button className="btn" onClick={share}>Share card</button>}
          <button className={canShareFile ? 'btn btn-quiet' : 'btn'} onClick={() => { download(); setDone('Saved. Attach it in WhatsApp.') }}>Download PNG</button>
          {!canShareFile && <a className="btn btn-quiet" href={`https://wa.me/?text=${encodeURIComponent(text)}`} target="_blank" rel="noreferrer">WhatsApp link</a>}
        </div>
      )}
      {done && <p className="muted" role="status">{done}</p>}
    </div>
  )
}
