import { useEffect, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { api, ApiError, appKey } from '../api'
import type { RecipeState, Status, UploadLimits } from '../types'
import './Upload.css'

const DEFAULT_LIMITS: UploadLimits = { maxVideoMinutes: 30, maxUploadMb: 2048 }
const PIPELINE: { label: string; status: Status[] }[] = [
  { label: 'Upload the video', status: ['UPLOADING'] },
  { label: 'Listen, watch and write the recipe', status: ['PROCESSING'] },
  { label: 'Ask Paati about the by-eye amounts', status: ['ASKING'] },
  { label: 'Recipe ready', status: ['READY'] },
]

function videoSeconds(file: File): Promise<number> {
  return new Promise((resolve, reject) => {
    const v = document.createElement('video')
    v.preload = 'metadata'
    v.onloadedmetadata = () => { URL.revokeObjectURL(v.src); resolve(v.duration) }
    v.onerror = () => reject(new Error('This file could not be read as a video.'))
    v.src = URL.createObjectURL(file)
  })
}

async function check(file: File, limits: UploadLimits): Promise<string | null> {
  if (!/\.(mp4|mov)$/i.test(file.name)) return 'Choose an .mp4 or .mov file.'
  if (file.size > limits.maxUploadMb * 1048576) return `This file is ${Math.round(file.size / 1048576)} MB. The limit is ${limits.maxUploadMb} MB.`
  const s = await videoSeconds(file)
  if (s > limits.maxVideoMinutes * 60) return `This video is ${Math.round(s / 60)} minutes long. The limit is ${limits.maxVideoMinutes} minutes; trim it and try again.`
  return null
}

export default function Upload() {
  const [params, setParams] = useSearchParams()
  const id = params.get('id')
  const nav = useNavigate()
  const [key, setKey] = useState(appKey.get())
  const [consent, setConsent] = useState(false)
  const [cook, setCook] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [state, setState] = useState<RecipeState | null>(null)
  const [limits, setLimits] = useState(DEFAULT_LIMITS)

  useEffect(() => { api.config().then(setLimits).catch(() => {}) }, []) // an older API without /config: defaults

  useEffect(() => {
    if (!id) return
    let stop = false, timer = 0
    const tick = async () => {
      // A dropped connection or a 5xx is not the end of the job: say so and keep polling. An unknown id is.
      const s = await api.getRecipe(id).catch((e: ApiError) => {
        const transient = !e.status || e.status >= 500
        if (!stop) setError(transient ? 'Lost the connection. Retrying…' : e.message)
        if (transient && !stop) timer = window.setTimeout(tick, 4000)
        return null
      })
      if (stop || !s) return
      setError(null)
      setState(s)
      if (s.status === 'READY' || s.status === 'ASKING') nav(`/recipe/${id}`, { replace: true })
      else if (s.status !== 'FAILED') timer = window.setTimeout(tick, 2000)
    }
    tick()
    return () => { stop = true; clearTimeout(timer) }
  }, [id, nav])

  async function start(file: File) {
    setError(null)
    setBusy(true)
    try {
      const problem = api.demo ? null : await check(file, limits)
      if (problem) return setError(problem)
      if (!api.demo) appKey.set(key)
      setState({ status: 'UPLOADING', stage: 'Uploading the video', progress: { done: 0, total: 1 }, recipe: null, videoUrl: null })
      const r = await api.createRecipe(file, consent, cook.trim() || undefined)
      setParams({ id: r.id })
    } catch (e) {
      setError((e as Error).message)
      setState(null)
    } finally { setBusy(false) }
  }

  if (state) return <Progress state={state} error={error} again={() => { setState(null); setError(null); setParams({}) }} />

  return (
    <main className="upload">
      <h1>Upload a cooking video</h1>
      <p className="muted">One dish, filmed while it is cooked. Up to {limits.maxVideoMinutes} minutes and {limits.maxUploadMb >= 1024 ? `${+(limits.maxUploadMb / 1024).toFixed(1)} GB` : `${limits.maxUploadMb} MB`}, as .mp4 or .mov. A big file takes a while to upload on a phone; Wi-Fi helps.</p>

      {!api.demo && (
        <label className="field">
          <span>App key</span>
          <input type="password" value={key} onChange={(e) => setKey(e.target.value)} autoComplete="off"
            placeholder="The key you were given for Andaaz" />
        </label>
      )}

      <label className="field">
        <span>Who is cooking? <small className="muted">(shown as the recipe's credit)</small></span>
        <input value={cook} maxLength={40} onChange={(e) => setCook(e.target.value)} placeholder="Paati" />
      </label>

      <label className="consent">
        <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
        <span>Paati and family agreed to this video being used.</span>
      </label>

      {error && <p className="error" role="alert">{error}</p>}
      <label className={`picker ${consent && !busy ? '' : 'picker-off'}`}>
        <input type="file" accept=".mp4,.mov,video/mp4,video/quicktime" disabled={!consent || busy || (!api.demo && !key)}
          onChange={(e) => e.target.files?.[0] && start(e.target.files[0])} />
        <strong>{busy ? 'Checking the video…' : 'Choose the video'}</strong>
        <span>{consent ? (api.demo || key ? 'From your phone or computer' : 'Enter the app key first') : 'Tick the agreement first'}</span>
      </label>

      {api.demo && (
        <button className="btn btn-quiet demo-try" disabled={!consent || busy}
          onClick={() => start(new File([], 'pongal.mp4', { type: 'video/mp4' }))}>
          Use the demo video instead
        </button>
      )}
    </main>
  )
}

function Progress({ state, error, again }: { state: RecipeState; error: string | null; again: () => void }) {
  const current = PIPELINE.findIndex((p) => p.status.includes(state.status))
  const pct = state.progress.total ? Math.round((state.progress.done / state.progress.total) * 100) : 0
  return (
    <main className="upload">
      <h1>{state.status === 'FAILED' ? 'This video could not be turned into a recipe' : 'Reading the video'}</h1>
      {state.status === 'FAILED' ? (
        <>
          <p className="error" role="alert">{state.stage || 'Processing failed. Upload the video again.'}</p>
          <button className="btn" onClick={again}>Try another video</button>
        </>
      ) : (
        <>
          <p className="stage" aria-live="polite">{state.stage || 'Starting'}</p>
          <div className="bar" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}>
            <i style={{ width: `${pct}%` }} />
          </div>
          <p className="muted">{state.progress.done} of {state.progress.total} parts done. You can leave this page open.</p>
        </>
      )}
      <ol className="pipeline">
        {PIPELINE.map((p, i) => (
          <li key={p.label} className={i < current ? 'done' : i === current ? 'now' : ''}>{p.label}</li>
        ))}
      </ol>
      {error && <p className="error" role="alert">{error}</p>}
    </main>
  )
}
