// Pantry from a photo: what is on the shelf, which family recipes it covers, and variations to cook now.
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import type { PantryResult } from '../types'
import './Pantry.css'

const MAX_SIDE = 1280   // big enough to read packet labels, small enough to send (well under 3 MB)

// Downscale in the browser with a canvas, so phone photos (5–15 MB) fit the API's limit.
async function toJpeg(file: File): Promise<string> {
  const img = await createImageBitmap(file)
  const k = Math.min(1, MAX_SIDE / Math.max(img.width, img.height))
  const canvas = document.createElement('canvas')
  canvas.width = Math.round(img.width * k)
  canvas.height = Math.round(img.height * k)
  canvas.getContext('2d')!.drawImage(img, 0, 0, canvas.width, canvas.height)
  return canvas.toDataURL('image/jpeg', 0.82)
}

export default function Pantry() {
  const [preview, setPreview] = useState<string | null>(null)
  const [result, setResult] = useState<PantryResult | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const pick = async (file: File | undefined) => {
    if (!file) return
    setResult(null); setError(null); setBusy(true)
    try {
      const url = await toJpeg(file)
      setPreview(url)
      setResult(await api.pantry(url.slice(url.indexOf(',') + 1)))
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="pantry">
      <h1>What can I cook?</h1>
      <p className="muted">Take a photo of your shelf or fridge. We list what we see and match it with the family's recipes.</p>
      <label className="btn pantry-pick">
        {preview ? 'Take another photo' : 'Take or choose a photo'}
        <input type="file" accept="image/*" capture="environment" onChange={(e) => pick(e.target.files?.[0])} hidden />
      </label>
      {preview && <img className="pantry-preview" src={preview} alt="Your pantry photo" />}
      {busy && <p className="muted" role="status">Looking at the shelf…</p>}
      {error && <p className="error" role="alert">{error}</p>}

      {result && (<>
        <h2>On the shelf</h2>
        <ul className="pantry-found">
          {result.found.map((f) => (
            <li key={f.canonical} className={`conf-${f.confidence}`}>
              {f.canonical}{f.local_name && <span lang="ta"> · {f.local_name}</span>}
              {f.confidence !== 'sure' && <em>{f.confidence === 'likely' ? 'probably' : 'not sure, not counted'}</em>}
            </li>
          ))}
        </ul>

        <h2>Our recipes you can cook</h2>
        {result.matches.length === 0 && <p className="muted">None of the family's recipes use what we can see.</p>}
        <ul className="pantry-matches">
          {result.matches.map((m) => (
            <li key={m.recipeId}>
              <Link to={`/recipe/${m.recipeId}`}><strong>{m.title}</strong></Link>
              <span className="cover" aria-label={`${Math.round(m.coverage * 100)}% of the ingredients`}>
                <span style={{ width: `${m.coverage * 100}%` }} />
              </span>
              <span className="muted">{Math.round(m.coverage * 100)}% of the ingredients (salt and water not counted)</span>
              {m.missing.length > 0 && <span>Still need: <b>{m.missing.join(', ')}</b></span>}
              {m.missing.length > 0 && <Link className="btn btn-quiet" to={`/groceries?recipe=${m.recipeId}`}>Buy what is missing</Link>}
            </li>
          ))}
        </ul>

        {result.variations.length > 0 && (<>
          <h2>Or cook a variation of {result.matches[0]?.title}</h2>
          <p className="note">Ideas written by the model. Code checked each one against your shelf and the recipe.</p>
          <ul className="pantry-vars">
            {result.variations.map((v) => (
              <li key={v.title} className={v.flagged ? 'flagged' : ''}>
                <strong>{v.title}</strong>
                <p>{v.why}</p>
                <p className="muted">Uses: {v.uses.join(', ')}</p>
                {v.flagged && <p className="pantry-flag">⚠ Needs {v.outside.join(', ')}, which is not on your shelf or in the recipe.</p>}
              </li>
            ))}
          </ul>
        </>)}
      </>)}
    </main>
  )
}
