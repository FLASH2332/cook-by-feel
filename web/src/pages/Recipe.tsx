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
import { Sheet } from '../components/CookHelp'
import { playSegment } from '../lib/clip'
import { creditLine } from '../lib/credits'
import type { Lang, RecipeState, Step } from '../types'
import { AiExplainer } from '../components/AiLabel'
import { onAskCook, Uncertain } from '../components/Uncertain'
import { VerifiedBadge } from '../components/VerifiedBadge'
import { noticeUncertainty } from '../lib/uncertainty'
import './Recipe.css'

type Tab = 'ingredients' | 'steps' | 'ask' | 'learn'
const TABS: [Tab, string][] = [['ingredients', 'Ingredients'], ['steps', 'Steps'], ['ask', 'Ask'], ['learn', 'Learn']]
/** A reload signs the video's address afresh, and a new address restarts the player: keep the one it is playing. */
const sameVideo = (old: RecipeState | null, next: RecipeState): RecipeState =>
  old?.videoUrl && next.videoUrl?.split('?')[0] === old.videoUrl.split('?')[0] ? { ...next, videoUrl: old.videoUrl } : next
const WIDE = 1000 // px: the options sit beside the video from here up (Recipe.css), over it below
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
  const renewed = useRef(0)
  const stopClip = useRef<() => void>(() => {})
  const [feedback, setFeedback] = useState(false)
  const [side, setSide] = useState(() => window.innerWidth >= WIDE)
  const dock = useRef<HTMLDivElement>(null)
  const [away, setAway] = useState(false) // the video is scrolled off: wide screens show it small in a corner
  const [tab, setTab] = useState<Tab>('ingredients')
  const [paatis, setPaatis] = useState(false) // "The original" toggle over your edits

  useEffect(() => {
    let timer = 0
    const load = () => api.getRecipe(id).then((s) => {
      if (s.status === 'UPLOADING' || s.status === 'PROCESSING') return nav(`/upload?id=${id}`, { replace: true })
      setState((old) => sameVideo(old, s))
      if (s.status === 'ASKING') timer = window.setTimeout(load, 10000) // the cook's answers arrive while we wait
    }).catch((e: Error) => setError(e.message))
    load()
    return () => clearTimeout(timer)
  }, [id, nav])

  const shown = !!state?.recipe
  useEffect(() => {
    if (!dock.current || typeof IntersectionObserver === 'undefined') return
    const seen = new IntersectionObserver(([e]) => setAway(!e.isIntersecting), { rootMargin: '-60px 0px 0px' }) // the app's top bar covers the first 56px
    seen.observe(dock.current)
    return () => seen.disconnect()
  }, [shown])
  useEffect(() => {
    const esc = (e: KeyboardEvent) => { if (e.key === 'Escape') setSide(false) }
    document.addEventListener('keydown', esc)
    return () => document.removeEventListener('keydown', esc)
  }, [])
  // "Ask the cook" on an unsure amount opens their questions.
  useEffect(() => onAskCook(() => {
    setTab('ask')
    setTimeout(() => document.getElementById('questions')?.scrollIntoView({ behavior: 'smooth', block: 'start' }))
  }), [])

  if (error) return <main><p className="error" role="alert">{error}</p></main>
  if (!state) return <main><p className="muted">Loading the recipe…</p></main>
  if (state.status === 'FAILED' || !state.recipe) {
    return <main><h1>No recipe</h1><p className="error">{state.stage || 'This video could not be turned into a recipe.'}</p></main>
  }
  const canEdit = state.canEdit !== false // older API replies and demo data: yes
  const r = forDish(paatis ? original(state.recipe) : state.recipe, dish)
  const reload = () => api.getRecipe(id).then((s) => setState((old) => sameVideo(old, s))).catch((e: Error) => setError(e.message))

  const play = (start: number, end: number, stepId: string | null = null) => {
    stopClip.current()
    setActive(stepId)
    stopClip.current = playSegment(video.current!, start, end)
  }
  // A little before and after: the model's time for a moment can be a second or two late.
  const seek = (t: number) => play(Math.max(0, t - 2), t + 3)
  const playStep = (s: Step) => play(s.start_s, s.end_s, s.id)
  // The kept address stops working after an hour: fetch a new one, at most once a minute.
  const renew = () => {
    if (Date.now() - renewed.current < 60_000) return
    renewed.current = Date.now()
    api.getRecipe(id).then(setState).catch(() => {})
  }
  const chooseLang = (l: Lang) => { setLang(l); saveLang(l) }
  const pick = (act: () => void) => () => { act(); if (window.innerWidth < WIDE) setSide(false) }

  const eye = r.ingredients.filter(byEye)
  const waiting = state.recipe.questions.filter((q) => q.status === 'open' || q.status === 'asked').length
  const ranged = eye.filter((i) => i.amount.metric_min !== null)

  return (
    <YoursContext.Provider value={{ recipeId: id, reload, paatis, canEdit }}><main className="recipe">
      <header className="recipe-head">
        <div>
          <h1>{state.recipe.title}</h1>
          <p className="muted credit-line">Serves {r.servings} · {creditLine(state.recipe)}</p>
          <div className="head-tools"><VerifiedBadge recipe={r} lang={lang} /><AiExplainer lang={lang} /></div>
        </div>
        <div className="recipe-cta">
          <Link className="btn" to={`/recipe/${id}/cook${dish ? `?dish=${dish}` : ''}`}>Cook along</Link>
          <button className="btn btn-quiet" aria-expanded={side} aria-controls="recipe-side" onClick={() => setSide(!side)}><span aria-hidden>☰</span> Options</button>
        </div>
      </header>
      <DishTabs recipe={state.recipe} value={dish} onChange={setDish} />

      <div className="count-banner" role="status">
        <span className="count"><b>{eye.length}</b> by-eye amounts</span>
        <span className="dots" aria-hidden />
        <span className="count"><b>{ranged.length}</b> measured ranges</span>
      </div>

      <div className="recipe-layout">
      <div className="recipe-body">
      <div ref={dock} className={`video-dock${away ? ' is-away' : ''}`}>
        <video ref={video} src={state.videoUrl ?? undefined} controls playsInline preload="metadata" onError={renew} />
      </div>

      {r.notices.map((n) => { const u = noticeUncertainty(n); return u ? <Uncertain key={n} items={[u]} lang={lang} /> : <p key={n} className="note">{n}</p> })}

      <div className="recipe-tabs" role="tablist" aria-label="Recipe sections">
        {TABS.map(([k, label]) => (
          <button key={k} role="tab" id={`tab-${k}`} aria-selected={tab === k} aria-controls={`panel-${k}`} onClick={() => setTab(k)}>{label}
            {k === 'ask' && waiting > 0 && <span className="tab-count" aria-label={`${waiting} questions for the cook`}>{waiting}</span>}</button>
        ))}
      </div>

      {(tab === 'ingredients' || tab === 'steps') && (
        <div className="lang-row">
          <div className="lang-toggle" role="group" aria-label="Language">
            {LANGS.map(([l, label]) => (
              <button key={l} lang={l} aria-pressed={lang === l} onClick={() => chooseLang(l)}>{label}</button>
            ))}
          </div>
        </div>)}
      <section role="tabpanel" id="panel-ingredients" aria-labelledby="tab-ingredients" hidden={tab !== 'ingredients'}>
        {r.allergens.length > 0 && (
          <p className="contains"><b>Contains</b> {r.allergens.map((a) => (
            <span key={a.allergen} className="chip chip-chilli">
              {a.allergen}: {a.ingredient_ids.map((x) => r.ingredients.find((i) => i.id === x)?.name ?? x).join(', ')}
            </span>))}</p>
        )}
        {canEdit && <YoursBar recipe={state.recipe} paatis={paatis} setPaatis={setPaatis} />}
        <p className="muted">Tap an ingredient for where its amount comes from, swaps and the moment in the video.</p>
        <Ingredients items={r.ingredients} seek={seek} lang={lang} />
        <details className="fold">
          <summary>Where each amount comes from</summary>
          <p>Amounts marked “estimated by code” are ranges computed by code from by-eye phrases; confirmed ones came from the cook.</p>
          <dl>
            <dt>said</dt><dd>Said out loud in the video.</dd>
            <dt>seen</dt><dd>Read from what the video shows, like the size of a scoop.</dd>
            <dt>on screen</dt><dd>Printed text in the video, like a packet label.</dd>
            <dt>the cook</dt><dd>The cook answered our question about it.</dd>
            <dt>family</dt><dd>A family measure you accepted, like “our katori = 150 ml”.</dd>
            <dt>estimated by code</dt><dd>A range from a table of by-eye phrases (“oru kai”, “konjam”). Ask the cook to confirm.</dd>
          </dl>
          <p className="muted">The bar next to each source shows how sure we are.</p>
        </details>
      </section>

      <section role="tabpanel" id="panel-steps" aria-labelledby="tab-steps" hidden={tab !== 'steps'}>
        <div className="steps-head">
          <p className="muted">Tap a step number to watch that part of the video.</p>
        </div>
        <Steps steps={r.steps} lang={lang} active={active} play={playStep} />
      </section>

      <div role="tabpanel" id="panel-ask" aria-labelledby="tab-ask" hidden={tab !== 'ask'}>
        <AskBox recipeId={id} steps={r.steps} lang={lang} play={(a, b) => play(a, b)} />
        <Questions state={state} ingredients={r.ingredients} />
      </div>

      <div role="tabpanel" id="panel-learn" aria-labelledby="tab-learn" hidden={tab !== 'learn'}>
        <details className="fold" open><summary>What it looks like</summary><Looks recipe={r} /></details>
        {r.ingredients.some((i) => i.role_tags?.length > 0) && <details className="fold"><summary>Why each ingredient</summary><Roles items={r.ingredients} /></details>}
        {r.variants?.length > 0 && <details className="fold"><summary>Ways to change it</summary><Variants variants={r.variants} /></details>}
        {r.utensils.length > 0 && <details className="fold"><summary>Utensils in the video</summary>
          <ul className="taplist">
            {r.utensils.map((u) => (
              <li key={u.id}>{u.frame_s !== null
                ? <button onClick={() => seek(u.frame_s!)}>{u.name}<span>{clock(u.frame_s)}</span></button>
                : <span className="plain">{u.name}</span>}</li>
            ))}
          </ul></details>}
        {r.screen_text.length > 0 && <details className="fold"><summary>Text seen in the video</summary>
          <ul className="taplist">
            {r.screen_text.map((x) => (
              <li key={x.t_s}><button onClick={() => seek(x.t_s)}>{x.text}<span>{clock(x.t_s)}</span></button></li>
            ))}
          </ul></details>}
      </div>
      </div>

      {side && <button className="more-scrim" aria-label="Close options" onClick={() => setSide(false)} />}
      <aside id="recipe-side" className={`recipe-side${side ? ' is-open' : ''}`} aria-label="Options">
        <header><h2>Options</h2><button onClick={() => setSide(false)} aria-label="Close options">✕</button></header>
        <h3>Cook it</h3>
        <Link className="more-item" to={`/recipe/${id}/together`}>👥 Cook together</Link>
        <Link className="more-item" to={`/cook-many?with=${id}`}>🍲 Cook with other dishes</Link>
        <Link className="more-item" to={`/recipe/${id}/plan`}>🪔 Plan for a festival</Link>
        <h3>Shop and share</h3>
        <Link className="more-item" to={`/groceries?recipe=${id}`}>🛒 Groceries</Link>
        <ExportMenu id={id} recipe={r} />
        {(canEdit || typeof state.sample === 'boolean') && <h3>This recipe</h3>}
        {canEdit && <button className="more-item" onClick={pick(() => setFeedback(true))}>★ How did it turn out?</button>}
        {typeof state.sample === 'boolean' && (
          <button className="more-item" aria-pressed={state.sample}
            onClick={() => setSample(id, !state.sample).then(reload).catch((x: Error) => setError(x.message))}>
            🌐 Show to everyone as a sample: {state.sample ? 'on' : 'off'}</button>)}
      </aside>
      </div>
      {feedback && <Sheet title="How did it turn out?" onClose={() => setFeedback(false)} lang={lang}><CookFeedback recipe={r} /></Sheet>}
    </main></YoursContext.Provider>
  )
}
