// Hands-free cook-along: an ingredients step, then one step per screen; named timers that carry across steps,
// steps read aloud on arrival, the video's clip per step, feedback any time. Implements CookController and registers
// what it can do as UI tools (lib/cookTools.ts) for the sous-chef, the fast path and WebMCP.
import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { api } from '../api'
import { ClipPlayer, type ClipHandle } from '../components/ClipPlayer'
import { CookIngredients } from '../components/CookIngredients'
import CookTimers from '../components/CookTimers'
import CookWhistle from '../components/CookWhistle'
import { SousChefSlot } from '../components/SousChefSlot'
import TogetherNow from '../components/TogetherNow'
import { isTogetherPlan } from '../lib/planParam'
import { cookProgress } from '../lib/togetherRun'
import { advance, byOrder, contexts, JOINT_COLOR, jumpTo, manyProgress, type Merged } from '../lib/cookMany'
import './CookMany.css'
import { SafeSwaps } from '../components/Swaps'
import { CookFeedback } from '../components/Feedback'
import { CheckButton, HelpSheets, HowButton } from '../components/CookHelp'
import { swapsText } from '../lib/sousChef/swaps'
import { clock as videoClock } from '../components/format'
import { forDish } from '../lib/dishes'
import type { CookAction, Panel } from '../lib/cookActions'
import { CookControllerContext, type CookControllerApi } from '../lib/cookController'
import { cookTools } from '../lib/cookTools'
import { registerTools } from '../lib/uiTools'
import { cookReducer, cookState, decodePlan, freshSession, loadSession, orderSteps, replan, stepTimerName, timing, type CookPlan } from '../lib/cookState'
import { LANG_NAMES, t, textIn, useLang } from '../lib/i18n'
import { beep, speak, spoken, useWakeLock } from '../lib/speech'
import { timerLeft } from '../lib/timers'
import { AiLabel } from '../components/AiLabel'
import { Uncertain, UncertainTag } from '../components/Uncertain'
import { stepIsUncertain, stepUncertainties } from '../lib/uncertainty'
import type { ChatAnswer, Lang, Recipe, Reference, RescueResult, Step } from '../types'

const CHECK_KINDS = ['look', 'smell', 'sound', 'touch']
const ALOUD_KEY = 'andaaz-read-aloud'
interface Alert { id: number; level: 'info' | 'warn' | 'urgent'; text: string; step: number | null }
const hhmm = (iso: string) => new Date(iso).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })

// Keyed so another recipe, dish or plan in the URL starts a fresh cook-along rather than reusing this one's state.
export default function CookPage({ plan, merged }: { plan?: CookPlan; merged?: Merged }) {
  const { id = '' } = useParams()
  const [params] = useSearchParams()
  return <Cook key={`${merged?.recipe.id ?? id}|${params.get('dish')}|${params.get('plan')}`} plan={plan} merged={merged} />
}

// `merged`: several recipes cooked at once (pages/CookManyRun.tsx): one recipe made of their parts, each step with its dish.
function Cook({ plan: planProp, merged }: { plan?: CookPlan; merged?: Merged }) {
  const { id: routeId = '' } = useParams()
  const id = merged?.recipe.id ?? routeId
  const [params] = useSearchParams()
  const dish = params.get('dish')  // cook one dish of a multi-dish video
  const storeKey = `andaaz-cook-${id}${dish ? `-${dish}` : ''}`
  const [lang, setLang] = useLang()
  const [recipe, setRecipe] = useState<Recipe | null>(merged?.recipe ?? null)
  const [videoUrl, setVideoUrl] = useState<string | null>(null)
  const [error, setError] = useState('')
  const [session, setSession] = useState(() => loadSession(localStorage.getItem(storeKey), Date.now()))
  const [resumable, setResumable] = useState(() => session.step > 0 || session.timers.length > 0)
  const [plan, setPlan] = useState<CookPlan | null>(() => planProp ?? (params.get('plan') ? decodePlan(params.get('plan')!) : null))
  const [started, setStarted] = useState(false)
  const [now, setNow] = useState(Date.now())
  const [checkin, setCheckin] = useState<null | 'ask' | 'wait'>(null)
  const [aloud, setAloud] = useState(() => localStorage.getItem(ALOUD_KEY) !== 'off')
  const [panel, setPanel] = useState<Panel>('none')
  // The ingredients sidebar: open beside the step on wide screens, over it on a phone. The sous-chef opens it too (show_panel).
  const [side, setSide] = useState<'ingredients' | 'swaps' | null>(() => (window.innerWidth >= 1280 ? 'ingredients' : null))
  const [alerts, setAlerts] = useState<Alert[]>([])
  const [pics, setPics] = useState<{ q: string; refs: Reference[] } | null>(null)
  const [fix, setFix] = useState<RescueResult | null>(null)
  const [menu, setMenu] = useState(false)       // the ⋯ menu in the top bar
  const [picking, setPicking] = useState(false)   // the 'What went wrong?' sheet
  // The session as of the last action, before React re-renders: tools read their result back from it at once.
  const sessionRef = useRef(session)
  useEffect(() => { sessionRef.current = session }, [session])
  const player = useRef<HTMLAudioElement | null>(null)
  const speech = useRef(0) // bumped on every read/silence so a late Polly URL can't talk over the next step
  const clip = useRef<ClipHandle | null>(null)

  useEffect(() => {
    if (merged) return
    api.getRecipe(id).then((r) => {
      if (r.recipe) { setRecipe(r.recipe); setVideoUrl(r.videoUrl) }
      else setError('The recipe is still being written. Come back when it is ready.')
    }).catch((e: Error) => setError(e.message))
  }, [id])
  useEffect(() => localStorage.setItem(storeKey, JSON.stringify(session)), [session, storeKey])

  useWakeLock(started)
  // Esc closes the drawer, sheets and the rescue picker.
  useEffect(() => {
    const esc = (e: KeyboardEvent) => { if (e.key === 'Escape') { setPanel('none'); setSide(null); setPicking(false) } }
    document.addEventListener('keydown', esc)
    return () => document.removeEventListener('keydown', esc)
  }, [])

  // Re-read the clock every second, and as soon as the phone is unlocked.
  useEffect(() => {
    const tick = () => setNow(Date.now())
    const h = setInterval(tick, 1000)
    document.addEventListener('visibilitychange', tick)
    return () => { clearInterval(h); document.removeEventListener('visibilitychange', tick) }
  }, [])

  const view = useMemo(() => (recipe ? forDish(recipe, dish) : null), [recipe, dish])
  const steps = useMemo(() => {
    if (!recipe) return []
    const base = orderSteps(view!, plan, dish)
    return merged ? byOrder(base, session.order).map((x) => ({ ...x, dish: x.step.src?.dish ?? x.dish })) : base
  }, [recipe, view, plan, dish, session.order]) // eslint-disable-line react-hooks/exhaustive-deps
  const n = steps.length
  const i = Math.min(session.step, n + 1)
  const cur = steps[i - 1]
  const step: Step | undefined = cur?.step
  const clipUrl = step?.src ? step.src.video_url : videoUrl // each step plays its own recipe's video
  const real = { rid: step?.src?.recipe_id ?? merged?.primary ?? id, sid: step?.src?.step_id ?? step?.id ?? null } // ids the API knows
  const dishColor = (d: string | null) => (d && merged?.colors[d]) || JOINT_COLOR
  const checkCues = step?.cues.filter((c) => CHECK_KINDS.includes(c.kind)) ?? []
  const stepOf = (stepId: string | null) => steps.findIndex((x) => x.step.id === stepId) + 1
  const own = cur ? session.timers.find((x) => x.label === stepTimerName(i, cur.dish)) : undefined

  function pushAlert(level: Alert['level'], text: string, at: number | null = null) {
    const a = { id: Date.now() + Math.random(), level, text, step: at }
    setAlerts((xs) => [...xs, a])
    // Urgent ones stay until dismissed; a held-action warning must not outlive its yes/no.
    if (level !== 'urgent') setTimeout(() => setAlerts((xs) => xs.filter((x) => x !== a)), level === 'info' ? 8000 : 30000)
  }

  // Fire each timer's alert once when it reaches zero, naming it and its step; offer to go there.
  useEffect(() => {
    const due = session.timers.filter((x) => !x.alerted && !x.pausedAt && timerLeft(x, now) === 0)
    if (!due.length) return
    beep(5)
    navigator.vibrate?.([500, 200, 500, 200, 500])
    for (const x of due) {
      const at = stepOf(x.step_id)
      const text = `${t(lang, 'timeUp')}: ${x.label}${at ? ` (${t(lang, 'step')} ${at})` : ''}`
      if ('Notification' in window && Notification.permission === 'granted') new Notification(text)
      speak(text, lang)
      pushAlert('urgent', text, at && at !== i ? at : null)
    }
    setSession((s) => ({ ...s, timers: s.timers.map((x) => (due.some((d) => d.id === x.id) ? { ...x, alerted: true } : x)) }))
  }, [now]) // eslint-disable-line react-hooks/exhaustive-deps

  function silence() {
    speech.current++
    player.current?.pause()
    if ('speechSynthesis' in window) speechSynthesis.cancel()
  }
  async function readAloud() {
    silence()
    if (lang === 'ta' || !view) return
    const mine = speech.current
    const url = step && !merged ? await api.stepAudio(id, step.id, lang).catch(() => null) : null // Polly's clip doesn't say the dish
    if (mine !== speech.current) return
    // In the page (not detached) so the sous-chef's echo filter sees it playing.
    if (url) { spoken.text = textIn(step!, lang); player.current?.remove(); player.current = document.body.appendChild(new Audio(url)); void player.current.play() }
    else speak(i === 0 ? `${t(lang, 'gather')}: ${view.ingredients.map((x) => x.name).join(', ')}`
      : step ? `${merged && cur.dish ? `${cur.dish}: ` : ''}${textIn(step, lang)}` : t(lang, 'servedWarm'), lang)
  }
  // Each step is read when you arrive at it; a step change stops whatever was being said.
  useEffect(() => {
    if (started && aloud) void readAloud()
    else silence()
  }, [started, i, lang, aloud]) // eslint-disable-line react-hooks/exhaustive-deps

  function run(a: CookAction) {
    if (a.type === 'goto_step' || a.type === 'timer' || a.type === 'ask_paati_note') {
      if (a.type === 'timer' && a.op === 'start' && 'Notification' in window && Notification.permission === 'default') void Notification.requestPermission()
      if (a.type === 'goto_step') { setCheckin(null); window.scrollTo(0, 0) }
      const before = sessionRef.current, at = Date.now()
      let after = cookReducer(before, a, steps, at)
      if (merged && isTogetherPlan(plan)) after = advance(before, after, steps, plan, at) // log it, start the dish's timer, reorder
      sessionRef.current = after
      setSession(after)
    }
    else if (a.type === 'read_step') void readAloud()
    else if (a.type === 'stop_speaking') silence()
    else if (a.type === 'show') {
      const list = a.panel === 'ingredients' || a.panel === 'swaps' ? a.panel : null
      if (list || a.panel === 'none') setSide(list)
      setPanel(list || a.panel === 'video' ? 'none' : a.panel)
      if (a.panel === 'video') clip.current?.play()
    }
    else if (a.type === 'video') { if (a.op === 'pause') clip.current?.pause(); else clip.current?.play() }
    else if (a.type === 'set_language') setLang(a.lang)
    else if (a.type === 'say') speak(a.text, lang) // shown in the sous-chef's conversation, not as a banner too
    else if (a.type === 'alert') { if (a.level !== 'info') speak(a.text, lang); pushAlert(a.level, a.text) }
    else if (a.type === 'feedback') setPanel('feedback')
    else if (a.type === 'replan') { if (plan) setPlan(replan(plan, steps, sessionRef.current, Date.now())); pushAlert('info', a.reason) }
  }
  const go = (to: number) => run({ type: 'goto_step', to })
  // A dish's timer ended: do its next part before the step you're on (which stays next), nothing is skipped.
  function jump(n: number) {
    const target = steps[n - 1]
    if (!target || n === i) return
    const order = jumpTo(steps.map((x) => x.step.id), i - 1, target.step.id)
    sessionRef.current = { ...sessionRef.current, order, stepAt: Date.now() }
    setSession(sessionRef.current)
    window.scrollTo(0, 0)
  }
  function next() {
    if (checkCues.length && checkin === null) setCheckin('ask')
    else go(i + 1)
  }

  async function pictures(name: string) {
    const refs = view?.references?.[name.toLowerCase()] ?? await api.references(name, 'ingredient')
    setPics({ q: name, refs })
    return refs.length ? `Showing ${Math.min(3, refs.length)} pictures of ${name}.` : `No pictures of ${name} found.`
  }
  async function ask(question: string) {
    const r = await api.chat(real.rid, question, real.sid, lang)
    return [r.answer, ...r.safety].join(' ')
  }
  async function rescue(problem: string) {
    const r = await api.rescue(real.rid, problem, lang, real.sid, sessionRef.current.allergic !== false)
    setFix(r)
    return [r.options.map((x) => `${x.text}${x.caution ? ` (${x.caution})` : ''}`).join(' / ') || 'No safe option for this recipe.', r.note, ...r.safety].join(' ')
  }
  function playVideo(from: number) {
    const at = steps.find((x) => x.step.start_s <= from && from < x.step.end_s)
    if (!at || !clip.current) return 'No video on this screen, or that time is outside the steps.'
    clip.current.playRange(from, at.step.end_s)
    return `Playing the video from ${videoClock(from)} (step ${steps.indexOf(at) + 1}).`
  }

  // The sous-chef's handle: always reads the latest render (and the session as of the last action).
  const snapshot = () => ({ ...cookState(merged?.primary ?? id, lang, sessionRef.current, steps, plan, Date.now(), (s) => textIn(s, lang),
    `${t(lang, 'gather')}: ${view?.ingredients.map((x) => x.name).join(', ')}`), read_aloud: aloud && lang !== 'ta' })
  const swaps = (name: string) => (view ? swapsText(view, name) : 'The recipe is not loaded yet.')
  const latest = useRef({ run, state: snapshot, plan, steps, pictures, ask, playVideo, rescue, swaps, utensils: view?.utensils ?? [] })
  useEffect(() => { latest.current = { run, plan, state: snapshot, steps, pictures, ask, playVideo, rescue, swaps, utensils: view?.utensils ?? [] } })
  const controller = useMemo<CookControllerApi>(() => ({
    state: () => latest.current.state(), run: (a) => latest.current.run(a), plan: () => latest.current.plan, setPlan,
    steps: () => latest.current.steps.map((x) => x.step), playVideo: (s) => latest.current.playVideo(s),
    pictures: (q) => latest.current.pictures(q), ask: (q) => latest.current.ask(q),
    rescue: (p) => latest.current.rescue(p), utensils: () => latest.current.utensils, swaps: (n) => latest.current.swaps(n),
    recipes: () => (merged ? contexts(merged, latest.current.steps.map((x) => x.step)) : undefined),
  }), [])
  useEffect(() => (started ? registerTools(cookTools(controller)) : undefined), [started, controller])

  if (error) return <main className="cook"><p className="error">{error}</p><Link to={`/recipe/${id}`}>Back to the recipe</Link></main>
  if (!view) return <main className="cook"><p>Loading the recipe…</p></main>

  const byId = new Map(view.ingredients.map((x) => [x.id, x]))
  const allergic = !!session.allergic
  const langBar = (
    <div className="cook-lang" role="group" aria-label="Language">
      {(['en', 'hi', 'ta'] as Lang[]).map((l) => (
        <button key={l} lang={l} aria-pressed={lang === l} onClick={() => setLang(l)}>{LANG_NAMES[l]}</button>
      ))}
    </div>
  )
  const where = (k: number) => (k === 0 ? t(lang, 'gather') : k > n ? t(lang, 'done') : `${t(lang, 'step')} ${k}`)
  const tm = timing(plan, steps, session, now)

  if (!started) {
    const named = view.allergens.map((a) =>
      `${a.allergen} (${a.ingredient_ids.map((x) => byId.get(x)?.name).join(', ')})`).join(', ')
    const running = session.timers.filter((x) => timerLeft(x, now) > 0).length
    return (
      <main className="cook cook-intro">
        {langBar}
        <h1>{view.title}</h1>
        {plan && <p className="cook-plan-line">{t(lang, 'serveAt')} {hhmm(plan.serve_at)} · {n} {t(lang, 'step')}</p>}
        {view.allergens.length > 0 && (
          <section className="allergy">
            <p className="allergy-q">{t(lang, 'allergyQ')} {named}?</p>
            <div className="yes-no">
              <button aria-pressed={session.allergic === true} onClick={() => setSession({ ...session, allergic: true })}>{t(lang, 'yes')}</button>
              <button aria-pressed={session.allergic === false} onClick={() => setSession({ ...session, allergic: false })}>{t(lang, 'no')}</button>
            </div>
            {allergic && <p className="allergy-note">{t(lang, 'allergyNote')}</p>}
            {allergic && <SafeSwaps recipe={view} lang={lang} />}
          </section>
        )}
        {resumable ? (
          <div className="cook-resume">
            <button className="btn-primary btn-huge" onClick={() => { setSession({ ...session, stepAt: Date.now() }); setStarted(true) }}>
              {t(lang, 'continueFrom')} {where(i)}{running ? ` · ${running} ${t(lang, 'timersRunning')}` : ''}
            </button>
            <button className="btn-huge" onClick={() => { setSession(freshSession(Date.now())); setResumable(false) }}>{t(lang, 'startOver')}</button>
          </div>
        ) : (
          <button className="btn-primary btn-huge" onClick={() => { setSession({ ...session, stepAt: Date.now() }); setStarted(true) }}>
            {t(lang, 'startCooking')}
          </button>
        )}
      </main>
    )
  }

  const whistle = step?.cues.find((c) => c.kind === 'whistle' && c.count)
  const close = () => setPanel('none')
  const body = i === 0 ? (
    <>
      <p className="cook-num">{t(lang, 'gather')}</p>
      <h1 className="cook-text cook-text-small">{view.title}</h1>
      {view.allergens.length > 0 && <p className="cook-allergens">⚠ {view.allergens.map((a) =>
        `${a.allergen}: ${a.ingredient_ids.map((x) => byId.get(x)?.name).join(', ')}`).join(' · ')}</p>}
      {!side && <CookIngredients recipe={view} lang={lang} current={[]} allergic={allergic} swaps />}
      {view.prep_ahead.length > 0 && <ul className="cook-prep">{view.prep_ahead.map((p) => <li key={p.id}>⏰ {p.text_en} ({p.lead_min} min)</li>)}</ul>}
      {view.utensils.length > 0 && <p className="cook-utensils">{view.utensils.map((u) => u.name).join(' · ')}</p>}
    </>
  ) : !step ? (
    <section className="cook-end">
      <h1>{t(lang, 'servedWarm')}</h1>
      <CheckButton lang={lang} />
      {merged ? merged.sources.map((s) => <p key={s.id}><Link className="btn-link" to={`/recipe/${s.id}`}>{s.title}</Link></p>)
        : <><CookFeedback recipe={view} /><Link className="btn-link" to={`/recipe/${id}`}>{view.title}</Link></>}
    </section>
  ) : (
    <>
      <p className="cook-num">{t(lang, 'step')} {i} <span>{t(lang, 'of')} {n}</span>
        {cur.dish && !merged && <span className="chip cook-dish">{cur.dish}</span>}</p>
      {merged && cur.dish && <p className="cook-dishbar" style={{ background: dishColor(cur.dish) }}>{cur.dish}</p>}
      {cur.plan && <p className="cook-plan-line">{hhmm(cur.plan.planned_start)}{cur.plan.helper && !merged ? ` · ${cur.plan.helper}` : ''}
        {' · '}{tm.behind_s > 60 ? <b className="is-behind">{Math.round(tm.behind_s / 60)} min {t(lang, 'behind')}</b> : t(lang, 'onTrack')}</p>}
      {isTogetherPlan(plan) && <TogetherNow plan={plan} now={new Date(now)} progress={merged ? manyProgress(plan, session.doneAt ?? {}, cur.step.id, session.stepAt) : cookProgress(plan, id, steps.slice(0, i - 1).map((x) => x.step.id), cur.step.id, session.stepAt, new Date(now))}
        onReplan={(r) => { if (r.suggestions[0]) run({ type: "alert", level: "info", text: r.suggestions[0] }) }} />}
      {clipUrl
        ? <ClipPlayer key={`clip-${step.id}`} src={clipUrl} start={step.start_s} end={step.end_s} poster={step.imageUrl} ref={clip}
            label={`${t(lang, 'watchStep')} · ${videoClock(step.start_s)}`} />
        : step.imageUrl && <img className="cook-img" src={step.imageUrl} alt="" width={480} height={270} />}
      <h1 className="cook-text" lang={lang}>{textIn(step, lang)}</h1>
      {stepIsUncertain(step, byId) && <p className="cook-uncertain"><UncertainTag lang={lang} /></p>}
      <Uncertain items={stepUncertainties(step)} lang={lang} />
      {lang !== 'en' && (lang === 'hi' ? step.text_hi : step.text_ta) && <AiLabel kind="translation" lang={lang} />}
      {lang === 'ta' && <p className="cook-note">{t(lang, 'noTamilVoice')}</p>}
      {allergic && step.ingredient_ids.map((x) => byId.get(x)).filter((x) => !!x && x.allergens.length > 0).map((x) => (
        <p key={x!.id} className="safety" role="alert">⚠ {t(lang, 'allergen')}: {x!.name} ({x!.allergens.join(', ')})</p>))}
      {step.safety.map((s) => <p key={s} className="safety" role="alert">⚠ {s}</p>)}
      {step.cues.length > 0 && (
        <ul className="cues">
          {step.cues.filter((c) => c.kind !== 'whistle').map((c) => (
            <li key={c.text_en} className={`cue cue-${c.kind}`}>{textIn(c, lang)}</li>
          ))}
        </ul>
      )}
      {whistle && <CookWhistle key={step.id} target={whistle.count!} lang={lang} />}
      {step.src?.wait && <p className="cook-note">⏱ {step.src.wait.name} · {step.src.wait.minutes} min: {t(lang, 'autoTimer')}</p>}
      <div className="timer-row">
        {step.duration_min && (!own || own.pausedAt || timerLeft(own, now) === 0) && (
          <button className="timer-start" onClick={() => run({ type: 'timer', op: 'start' })}>
            ⏱ {own?.pausedAt && timerLeft(own, now) > 0 ? t(lang, 'resume') : t(lang, 'startTimer')}: {step.duration_min} min</button>
        )}
        <button className="timer-new" onClick={() => setPanel('timers')}>+ {t(lang, 'newTimer')}</button>
      </div>
      <div className="help-row"><HowButton step={step} utensils={view.utensils} lang={lang} /><CheckButton lang={lang} /></div>
    </>
  )

  return (
    <CookControllerContext.Provider value={controller}>
      <div className={`cook-layout${side ? ' has-side' : ''}`}>
        <aside id="cook-side" className={`cook-side${side ? ' is-open' : ''}`} aria-label={t(lang, 'ingredients')}>
          <header><h2>{t(lang, 'ingredients')}</h2><button className="cook-side-close" onClick={() => setSide(null)} aria-label={t(lang, 'close')}>✕</button></header>
          <CookIngredients recipe={view} lang={lang} current={step?.ingredient_ids ?? []} allergic={allergic} swaps={side === 'swaps' || i === 0} />
          {(side === 'swaps' || allergic) && view.allergens.length > 0 && <SafeSwaps recipe={view} lang={lang} />}
          {session.notes.length > 0 && <><h3>{t(lang, 'notes')}</h3><ul className="cook-notes">{session.notes.map((x, k) => <li key={k}>{x}</li>)}</ul></>}
        </aside>

        <main className="cook cook-step">
          <header className="cook-top">
            <Link className="cook-exit" to={merged ? '/cook-many' : `/recipe/${id}`} aria-label={t(lang, 'leaveCook')}>✕</Link>
            <button className="chip-btn" onClick={() => setSide(side ? null : 'ingredients')} aria-expanded={!!side} aria-controls="cook-side">
              🧺 {t(lang, 'ingredients')}</button>
            <button className="chip-btn" onClick={() => setPicking(true)}>🛟 {t(lang, 'fixBtn')}</button>
            <div className="cook-more">
              <button className="chip-btn" aria-label={t(lang, 'more')} aria-haspopup="true" aria-expanded={menu} onClick={() => setMenu(!menu)}>⋯</button>
              {menu && <button className="more-scrim" aria-label={t(lang, 'close')} onClick={() => setMenu(false)} />}
              <div className="cook-menu" hidden={!menu} onKeyDown={(e) => e.key === 'Escape' && setMenu(false)}>
                {langBar}
                <label className="cook-aloud"><input type="checkbox" checked={aloud}
                  onChange={(e) => { setAloud(e.target.checked); localStorage.setItem(ALOUD_KEY, e.target.checked ? 'on' : 'off') }} />
                  {t(lang, 'readSteps')}</label>
                {!merged && <button className="more-item" onClick={() => { setMenu(false); setPanel('feedback') }}>★ {t(lang, 'feedbackBtn')}</button>}
                {plan && <button className="more-item" onClick={() => { setMenu(false); setPanel('plan') }}>🗓 {t(lang, 'plan')}</button>}
              </div>
            </div>
          </header>

          {alerts.length > 0 && (
            <div className="cook-alerts" aria-live="assertive">
              {alerts.map((a) => (
                <p key={a.id} className={`cook-alert is-${a.level}`}>
                  <span>{a.text}</span>
                  {a.step !== null && <button onClick={() => { (merged ? jump : go)(a.step!); setAlerts((xs) => xs.filter((x) => x !== a)) }}>{t(lang, 'goToStep')}</button>}
                  <button onClick={() => setAlerts((xs) => xs.filter((x) => x !== a))} aria-label={t(lang, 'close')}>✕</button>
                </p>
              ))}
            </div>
          )}
          <SousChefSlot />

          <ol className="kolam" aria-label={`${where(i)} ${t(lang, 'of')} ${n}`}>
            {Array.from({ length: n + 1 }, (_, k) => (
              <li key={k} className={`${k < i ? 'done' : k === i ? 'now' : ''}${k === 0 ? ' is-gather' : ''}`}>
                <button onClick={() => go(k)} aria-label={where(k)} aria-current={k === i ? 'step' : undefined} />
              </li>
            ))}
          </ol>
          {body}

          <div className="cook-dock">
            {checkin && step && <CookCheckin step={step} recipeId={real.rid} lang={lang} phase={checkin} cues={checkCues.map((c) => textIn(c, lang))}
              onYes={() => go(i + 1)} onNotYet={() => setCheckin('wait')} />}
            <CookTimers timers={session.timers} now={now} lang={lang} stepOf={stepOf} here={i} run={run} goTo={go} />
            <nav className="cook-nav">
              <button onClick={() => go(i - 1)} disabled={i === 0}>{t(lang, 'back')}</button>
              <button onClick={() => void readAloud()} disabled={lang === 'ta'} aria-label={t(lang, 'readAloud')}>🔊</button>
              {i <= n && <button className="btn-primary" onClick={next}>{i === n ? t(lang, 'done') : t(lang, 'next')}</button>}
            </nav>
          </div>
        </main>

        <HelpSheets recipeId={real.rid} step={step && { ...step, id: real.sid! }} lang={lang} onRescue={(p) => void rescue(p)} />
        {pics && <Sheet title={pics.q} onClose={() => setPics(null)} lang={lang}>
          <div className="cook-pics">{pics.refs.slice(0, 3).map((r) => (
            <figure key={r.url}><img src={r.thumb} alt={r.title} loading="lazy" /><figcaption>{r.author} · {r.license} <AiLabel kind="reference" lang={lang} /></figcaption></figure>))}
          </div>
        </Sheet>}
        {picking && <Sheet title={t(lang, 'fixAsk')} onClose={() => setPicking(false)} lang={lang}>
          <div className="rescue-chips">
            {['too salty', 'too sweet', 'too spicy', 'too runny', 'too thick', 'burnt', 'lumps', 'bland', 'too sour'].map((p) => (
              <button key={p} className="chip-btn" onClick={() => { setPicking(false); void rescue(p) }}>{p}</button>))}
          </div>
          <form onSubmit={(e) => { e.preventDefault(); const q = new FormData(e.currentTarget).get('q') as string; if (q.trim()) { setPicking(false); void rescue(q.trim()) } }}>
            <input name="q" lang={lang} placeholder={t(lang, 'fixAsk')} aria-label={t(lang, 'fixAsk')} />
            <button className="btn-primary">OK</button>
          </form>
        </Sheet>}
        {fix && <Sheet title={t(lang, 'rescueTitle')} onClose={() => setFix(null)} lang={lang}>
          <p className="rescue-note">{fix.note}</p>
          <ol className="rescue-list">{fix.options.map((x) => (
            <li key={x.id}><b>{x.text}</b><p>{x.why}</p>
              {x.caution && <p className="rescue-caution">⚠ {x.caution}</p>}
              <small>{x.suits}{x.needs_stove ? ' · 🔥' : ''}{x.minutes ? ` · ~${x.minutes} min` : ''}</small></li>))}
          </ol>
          {fix.safety.map((w) => <p key={w} className="rescue-caution">⚠ {w}</p>)}
          {fix.filtered.length > 0 && <details><summary>{t(lang, 'rescueSkipped')}</summary>
            <ul>{fix.filtered.map((x) => <li key={x.id}>{x.do} <small>{x.why}</small></li>)}</ul></details>}
          <small>{fix.disclosure}</small> <AiLabel kind="rescue" lang={lang} />
        </Sheet>}
        {panel === 'feedback' && !merged && <Sheet title={t(lang, 'feedbackBtn')} onClose={close} lang={lang}><CookFeedback recipe={view} /></Sheet>}
        {panel === 'timers' && <Sheet title={t(lang, 'newTimer')} onClose={close} lang={lang}>
          <NewTimer lang={lang} minutes={step?.duration_min ?? 5} start={(name, minutes) => { run({ type: 'timer', op: 'start', name, minutes, step_id: step?.id }); close() }} />
        </Sheet>}
        {panel === 'plan' && plan && <Sheet title={t(lang, 'plan')} onClose={close} lang={lang}>
          <p>{t(lang, 'serveAt')} <b>{hhmm(plan.serve_at)}</b>{tm.projected_finish && tm.behind_s > 60 ? ` → ${hhmm(tm.projected_finish)} (${Math.round(tm.behind_s / 60)} min ${t(lang, 'behind')})` : ''}</p>
          <ol className="cook-seq">{steps.map((x, k) => (
            <li key={x.step.id} className={k + 1 === i ? 'is-now' : ''}>
              <button onClick={() => { go(k + 1); close() }}>
                <b>{x.plan ? hhmm(x.plan.planned_start) : '—'}</b> {x.dish && <span className="chip">{x.dish}</span>} {textIn(x.step, lang)}
              </button>
            </li>))}
          </ol>
        </Sheet>}
      </div>
    </CookControllerContext.Provider>
  )
}

function Sheet({ title, onClose, lang, children }: { title: string; onClose: () => void; lang: Lang; children: ReactNode }) {
  return (
    <div className="sheet-bg" onClick={onClose}>
      <section className="sheet" role="dialog" aria-label={title} onClick={(e) => e.stopPropagation()}>
        <header><h2>{title}</h2><button onClick={onClose} aria-label={t(lang, 'close')}>✕</button></header>
        {children}
      </section>
    </div>
  )
}

function NewTimer({ lang, minutes, start }: { lang: Lang; minutes: number; start: (name: string, minutes: number) => void }) {
  const [name, setName] = useState('')
  const [min, setMin] = useState(String(minutes))
  return (
    <form className="new-timer" onSubmit={(e) => { e.preventDefault(); start(name.trim() || `${t(lang, 'newTimer')} ${new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}`, Number(min)) }}>
      <input value={name} onChange={(e) => setName(e.target.value)} placeholder={t(lang, 'timerName')} aria-label={t(lang, 'timerName')} autoFocus />
      <label><input type="number" min="0.5" step="0.5" value={min} onChange={(e) => setMin(e.target.value)} /> {t(lang, 'minutes')}</label>
      <button className="btn-primary" disabled={!(Number(min) > 0)}>⏱ {t(lang, 'startTimer')}</button>
    </form>
  )
}

function CookCheckin({ step, recipeId, lang, phase, cues, onYes, onNotYet }: {
  step: Step; recipeId: string; lang: Lang; phase: 'ask' | 'wait'; cues: string[]; onYes: () => void; onNotYet: () => void
}) {
  const [q, setQ] = useState('')
  const [reply, setReply] = useState<ChatAnswer | null>(null)
  const [busy, setBusy] = useState(false)
  async function ask() {
    setBusy(true)
    setReply(await api.chat(recipeId, q, step.src?.step_id ?? step.id, lang).catch((e: Error) => ({ answer: e.message, citations: [], safety: [] })))
    setBusy(false)
  }
  return (
    <section className="checkin" role="dialog" aria-label={t(lang, 'isItLikeThis')}>
      <p className="checkin-cue" lang={lang}>{cues.join(', ')}</p>
      <p className="checkin-q">{t(lang, 'isItLikeThis')}</p>
      <div className="yes-no">
        <button className="btn-primary" onClick={onYes}>{t(lang, 'yes')}</button>
        <button onClick={onNotYet}>{t(lang, 'notYet')}</button>
      </div>
      <CheckButton lang={lang} />
      {phase === 'wait' && (
        <>
          <p className="checkin-wait">{t(lang, 'waitMore')}</p>
          <form className="checkin-ask" onSubmit={(e) => { e.preventDefault(); if (q.trim()) void ask() }}>
            <input value={q} onChange={(e) => setQ(e.target.value)} placeholder={t(lang, 'askQuestion')} aria-label={t(lang, 'askQuestion')} />
            <button disabled={busy || !q.trim()}>{t(lang, 'ask')}</button>
          </form>
          {reply && <p className="checkin-reply">{reply.answer} <AiLabel kind="chat" lang={lang} />{reply.safety.map((s) => <strong key={s}> ⚠ {s}</strong>)}</p>}
        </>
      )}
    </section>
  )
}

