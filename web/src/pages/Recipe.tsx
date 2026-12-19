import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api } from '../api'
import { AskBox } from '../components/AskBox'
import { ExportMenu } from '../components/ExportMenu'
import { DishTabs } from '../components/DishTabs'
import { forDish } from '../lib/dishes'
import { byEye, clock, savedLang, saveLang } from '../components/format'
import { Ingredients } from '../components/Ingredients'
import { setSample } from '../services/account'
import { Looks } from '../components/Looks'
import { Questions } from '../components/Questions'
import { Roles } from '../components/Roles'
import { Steps } from '../components/Steps'
import { Variants } from '../components/Swaps'
import { original, YoursContext } from '../components/personal'
import { YoursBar } from '../components/Yours'
import { CookFeedback } from '../components/Feedback'
import { playSegment } from '../lib/clip'
import { creditLine } from '../lib/credits'
import type { Lang, RecipeState, Step } from '../types'
import { AiExplainer } from '../components/AiLabel'
import { ProofPane } from '../components/ProofPane'
import { Uncertain } from '../components/Uncertain'
import { VerifiedBadge } from '../components/VerifiedBadge'
import { noticeUncertainty } from '../lib/uncertainty'
import { useFlag } from '../lib/settings'
import { ProofProvider } from '../lib/useProof'
import './Recipe.css'

type Tab = 'ingredients' | 'steps' | 'notes'
const TABS: [Tab, string][] = [['ingredients', 'Ingredients'], ['steps', 'Steps'], ['notes', 'Notes']]
const LANGS: [Lang, string][] = [['en', 'English'], ['hi', 'हिन्दी'], ['ta', 'தமிழ்']]

export default function Recipe() {
  const { id = '' } = useParams()
  const nav = useNavigate()
  const [state, setState] = useState<RecipeState | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [lang, setLang] = useState<Lang>(savedLang)
  const [active, setActive] = useState<string | null>(null)
  const [dish, setDish] = useState<string | null>(null)
  const video = useRef<HTMLVideoElement>(null)
  const stopClip = useRef<() => void>(() => {})
  const [feedback, setFeedback] = useState(false)
  const [more, setMore] = useState(false)
  const [tab, setTab] = useState<Tab>('ingredients')
  const [paatis, setPaatis] = useState(false) // "Paati's original" toggle over your edits
  const [proofOn, setProofOn] = useFlag('andaaz-proof', true)

  useEffect(() => {
    let timer = 0
    const load = () => api.getRecipe(id).then((s) => {
      if (s.status === 'UPLOADING' || s.status === 'PROCESSING') return nav(`/upload?id=${id}`, { replace: true })
      setState(s)
      if (s.status === 'ASKING') timer = window.setTimeout(load, 10000) // Paati's answers arrive while we wait
    }).catch((e: Error) => setError(e.message))
    load()
    return () => clearTimeout(timer)
  }, [id, nav])

  if (error) return <main><p className="error" role="alert">{error}</p></main>
  if (!state) return <main><p className="muted">Loading the recipe…</p></main>
  if (state.status === 'FAILED' || !state.recipe) {
    return <main><h1>No recipe</h1><p className="error">{state.stage || 'This video could not be turned into a recipe.'}</p></main>
  }
  const canEdit = state.canEdit !== false // older API replies and demo data: yes
  const r = forDish(paatis ? original(state.recipe) : state.recipe, dish)
  const reload = () => api.getRecipe(id).then(setState).catch((e: Error) => setError(e.message))

  const seek = (t: number) => {
    stopClip.current()
    setActive(null)
    const v = video.current!
    v.currentTime = t
    v.scrollIntoView({ block: 'nearest', behavior: 'smooth' })
  }
  const play = (start: number, end: number, stepId: string | null = null) => {
    stopClip.current()
    setActive(stepId)
    stopClip.current = playSegment(video.current!, start, end)
  }
  const playStep = (s: Step) => play(s.start_s, s.end_s, s.id)
  const chooseLang = (l: Lang) => { setLang(l); saveLang(l) }

  const dock = (
    <div className="video-dock">
      <video ref={video} src={state.videoUrl ?? undefined} controls playsInline preload="metadata" />
    </div>
  )
  const eye = r.ingredients.filter(byEye)
  const ranged = eye.filter((i) => i.amount.metric_min !== null)

  return (
    <YoursContext.Provider value={{ recipeId: id, reload, paatis, canEdit }}><ProofProvider recipe={r} enabled={proofOn}><main className={`recipe${proofOn ? ' has-proof' : ''}`}>
      <header className="recipe-head">
        <h1>{state.recipe.title}</h1>
        <p className="muted">Serves {r.servings} as cooked in the video. {r.mode === 'live' ? 'Recorded live.' : 'From an uploaded video.'}</p>
        <p className="muted credit-line">{creditLine(state.recipe)}</p>
        <VerifiedBadge recipe={r} lang={lang} />
        <p className="head-tools">
          <AiExplainer lang={lang} />
        </p>
      </header>
      <DishTabs recipe={state.recipe} value={dish} onChange={setDish} />

      <div className="count-banner" role="status">
        <span className="count"><b>{eye.length}</b> by-eye amounts</span>
        <span className="dots" aria-hidden />
        <span className="count"><b>{ranged.length}</b> measured ranges</span>
      </div>

      <div className="recipe-layout">
      {proofOn
        ? <aside className="proof-pane" aria-label="Proof">{dock}<ProofPane lang={lang} seek={seek} replay={(a, b) => play(a, b)} /></aside>
        : dock}
      <div className="recipe-body">

      <div className="recipe-bar">
      <div className="recipe-cta">
        <Link className="btn" to={`/recipe/${id}/cook${dish ? `?dish=${dish}` : ''}`}>Cook along</Link>
        <div className="more">
          <button className="btn btn-quiet more-btn" aria-expanded={more} aria-haspopup="true" onClick={() => setMore(!more)}>More <span aria-hidden>⋯</span></button>
          {more && <button className="more-scrim" aria-label="Close menu" onClick={() => setMore(false)} />}
          <div className="more-menu" hidden={!more} onKeyDown={(e) => e.key === 'Escape' && setMore(false)}>
              {canEdit && <button className="more-item" onClick={() => { setFeedback(!feedback); setMore(false) }}>How did it turn out?</button>}
              <button className="more-item" aria-pressed={proofOn} onClick={() => setProofOn(!proofOn)}>Proof panel: {proofOn ? 'on' : 'off'}</button>
              {typeof state.sample === 'boolean' && (
                <button className="more-item" aria-pressed={state.sample}
                  onClick={() => setSample(id, !state.sample).then(reload).catch((x: Error) => setError(x.message))}>
                  Show to everyone as a sample: {state.sample ? 'on' : 'off'}</button>)}
            </div>
        </div>
      </div>
      <div className="recipe-actions">
        <Link className="btn btn-quiet" to={`/recipe/${id}/together`}>Cook together</Link>
        <Link className="btn btn-quiet" to={`/recipe/${id}/plan`}>Plan for a festival</Link>
        <Link className="btn btn-quiet" to={`/cook-many?with=${id}`}>Cook with other dishes</Link>
        <Link className="btn btn-quiet" to={`/groceries?recipe=${id}`}>Groceries</Link>
        <ExportMenu id={id} recipe={r} />
      </div>
      </div>
      <div className="recipe-tabs" role="tablist" aria-label="Recipe sections">
        {TABS.map(([k, label]) => (
          <button key={k} role="tab" id={`tab-${k}`} aria-selected={tab === k} aria-controls={`panel-${k}`} onClick={() => setTab(k)}>{label}</button>
        ))}
      </div>
      {feedback && <CookFeedback recipe={r} />}

      {r.notices.map((n) => { const u = noticeUncertainty(n); return u ? <Uncertain key={n} items={[u]} lang={lang} /> : <p key={n} className="note">{n}</p> })}

      <div role="tabpanel" id="panel-ingredients" aria-labelledby="tab-ingredients" hidden={tab !== 'ingredients'}>
      <section>
        <h2>Ingredients</h2>
        {canEdit && <YoursBar recipe={state.recipe} paatis={paatis} setPaatis={setPaatis} />}
        <p className="note">Amounts marked “estimated by code” are ranges computed by code from Paati's by-eye phrases;
          confirmed ones came from Paati.</p>
        <Ingredients items={r.ingredients} seek={seek} lang={lang} />
        <details className="explainer">
          <summary>Where each amount comes from</summary>
          <dl>
            <dt>said</dt><dd>Paati said it out loud in the video.</dd>
            <dt>seen</dt><dd>Read from what the video shows, like the size of a scoop.</dd>
            <dt>on screen</dt><dd>Printed text in the video, like a packet label.</dd>
            <dt>Paati</dt><dd>Paati answered our question about it.</dd>
            <dt>family</dt><dd>A family measure you accepted, like “our katori = 150 ml”.</dd>
            <dt>estimated by code</dt><dd>A range from a table of by-eye phrases (“oru kai”, “konjam”). Ask Paati to confirm.</dd>
          </dl>
          <p className="muted">The bar next to each source shows how sure we are.</p>
        </details>
      </section>

      <Looks recipe={r} />
      <Roles items={r.ingredients} />
      <Variants variants={r.variants} />

      {r.allergens.length > 0 && (
        <section className="note note-chilli allergens">
          <h3>Contains</h3>
          <p>{r.allergens.map((a) => (
            <span key={a.allergen} className="chip chip-chilli">
              {a.allergen}: {a.ingredient_ids.map((x) => r.ingredients.find((i) => i.id === x)?.name ?? x).join(', ')}
            </span>
          ))}</p>
          <p className="muted">For your information only; nothing is removed. You will be asked about allergies before cooking along.</p>
        </section>
      )}

      </div>

      <div role="tabpanel" id="panel-notes" aria-labelledby="tab-notes" hidden={tab !== 'notes'}>
      {(r.utensils.length > 0 || r.screen_text.length > 0) && (
        <section className="kit">
          {r.utensils.length > 0 && (<>
            <h2>Utensils</h2>
            <ul className="taplist">
              {r.utensils.map((u) => (
                <li key={u.id}>{u.frame_s !== null
                  ? <button onClick={() => seek(u.frame_s!)}>{u.name}<span>{clock(u.frame_s)}</span></button>
                  : <span className="plain">{u.name}</span>}</li>
              ))}
            </ul>
          </>)}
          {r.screen_text.length > 0 && (<>
            <h2>Text seen in the video</h2>
            <ul className="taplist">
              {r.screen_text.map((t) => (
                <li key={t.t_s}><button onClick={() => seek(t.t_s)}>{t.text}<span>{clock(t.t_s)}</span></button></li>
              ))}
            </ul>
          </>)}
        </section>
      )}

      <Questions state={state} ingredients={r.ingredients} />
      </div>

      <div role="tabpanel" id="panel-steps" aria-labelledby="tab-steps" hidden={tab !== 'steps'}>
      <section>
        <div className="steps-head">
          <h2>Steps</h2>
          <div className="lang-toggle" role="group" aria-label="Language">
            {LANGS.map(([l, label]) => (
              <button key={l} lang={l} aria-pressed={lang === l} onClick={() => chooseLang(l)}>{label}</button>
            ))}
          </div>
        </div>
        <p className="muted">Tap a step number to watch that part of the video.</p>
        <Steps steps={r.steps} lang={lang} active={active} play={playStep} videoUrl={state.videoUrl} />
      </section>

      <AskBox recipeId={id} steps={r.steps} lang={lang} play={(a, b) => play(a, b)} />
      </div>
      </div>
      </div>
    </main></ProofProvider></YoursContext.Provider>
  )
}
