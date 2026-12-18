// Hands-free cook-along: one step per screen, timers, whistle counter, read aloud, voice commands.
import { useEffect, useRef, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { api } from '../api'
import CookTimers from '../components/CookTimers'
import CookWhistle from '../components/CookWhistle'
import { SafeSwaps } from '../components/Swaps'
import { CookFeedback } from '../components/Feedback'
import { matchCommand, type Command } from '../lib/commands'
import { forDish } from '../lib/dishes'
import { LANG_NAMES, t, textIn, useLang } from '../lib/i18n'
import { beep, speak, useWakeLock } from '../lib/speech'
import { timerLeft, type Timer } from '../lib/timers'
import type { Amount, ChatAnswer, Ingredient, Lang, Recipe, Step } from '../types'

interface Saved { step: number; allergic: boolean | null; timers: Timer[] }
const CHECK_KINDS = ['look', 'smell', 'sound', 'touch']

export default function Cook() {
  const { id = '' } = useParams()
  const dish = useSearchParams()[0].get('dish')  // cook one dish of a multi-dish video
  const storeKey = `andaaz-cook-${id}${dish ? `-${dish}` : ''}`
  const [lang, setLang] = useLang()
  const [recipe, setRecipe] = useState<Recipe | null>(null)
  const [error, setError] = useState('')
  const [saved, setSaved] = useState<Saved>(() =>
    JSON.parse(localStorage.getItem(storeKey) ?? 'null') ?? { step: 0, allergic: null, timers: [] })
  const [started, setStarted] = useState(false)
  const [now, setNow] = useState(Date.now())
  const [checkin, setCheckin] = useState<null | 'ask' | 'wait'>(null)
  const [voice, setVoice] = useState(false)
  const player = useRef<HTMLAudioElement | null>(null)

  const update = (p: Partial<Saved>) => setSaved((s) => {
    const next = { ...s, ...p }
    localStorage.setItem(storeKey, JSON.stringify(next))
    return next
  })

  useEffect(() => {
    api.getRecipe(id).then((r) => {
      if (r.recipe) setRecipe(forDish(r.recipe, dish))
      else setError('The recipe is still being written. Come back when it is ready.')
    }).catch((e: Error) => setError(e.message))
  }, [id, dish])

  useWakeLock(started)

  // Re-read the clock every second, and as soon as the phone is unlocked.
  useEffect(() => {
    const tick = () => setNow(Date.now())
    const h = setInterval(tick, 1000)
    document.addEventListener('visibilitychange', tick)
    return () => { clearInterval(h); document.removeEventListener('visibilitychange', tick) }
  }, [])

  // Fire each timer's alert once when it reaches zero.
  useEffect(() => {
    const due = saved.timers.filter((x) => !x.alerted && !x.pausedAt && timerLeft(x, now) === 0)
    if (!due.length) return
    beep(5)
    navigator.vibrate?.([500, 200, 500, 200, 500])
    for (const x of due) {
      if ('Notification' in window && Notification.permission === 'granted') new Notification(`${t(lang, 'timeUp')}: ${x.label}`)
      speak(`${t(lang, 'timeUp')}. ${x.label}`, lang)
    }
    update({ timers: saved.timers.map((x) => (due.includes(x) ? { ...x, alerted: true } : x)) })
  }, [now]) // eslint-disable-line react-hooks/exhaustive-deps

  const steps = recipe?.steps ?? []
  const i = Math.min(saved.step, Math.max(0, steps.length - 1))
  const step: Step | undefined = steps[i]
  const checkCues = step?.cues.filter((c) => CHECK_KINDS.includes(c.kind)) ?? []

  function go(to: number) {
    setCheckin(null)
    update({ step: Math.max(0, Math.min(steps.length, to)) })
    window.scrollTo(0, 0)
  }
  function next() {
    if (checkCues.length && checkin === null) setCheckin('ask')
    else go(i + 1)
  }

  function startTimer() {
    if (!step?.duration_min) return
    if ('Notification' in window && Notification.permission === 'default') void Notification.requestPermission()
    const label = `${t(lang, 'step')} ${i + 1}`
    update({ timers: [...saved.timers, { id: `${step.id}-${Date.now()}`, label, durationMin: step.duration_min, startedAt: Date.now(), pausedAt: null, alerted: false }] })
  }

  async function readAloud() {
    if (!step || lang === 'ta') return
    const url = await api.stepAudio(id, step.id, lang).catch(() => null)
    if (url) { player.current?.pause(); player.current = new Audio(url); void player.current.play() }
    else speak(textIn(step, lang), lang)
  }

  function silence() {
    player.current?.pause()
    if ('speechSynthesis' in window) speechSynthesis.cancel()
  }

  const onCommand = (c: Command) => {
    if (c === 'next') next()
    else if (c === 'back') go(i - 1)
    else if (c === 'repeat') void readAloud()
    else if (c === 'start_timer') startTimer()
    else silence()
  }
  const listening = useCommands(voice && started, lang, onCommand)

  if (error) return <main className="cook"><p className="error">{error}</p><Link to={`/recipe/${id}`}>Back to the recipe</Link></main>
  if (!recipe) return <main className="cook"><p>Loading the recipe…</p></main>

  const byId = new Map(recipe.ingredients.map((x) => [x.id, x]))
  const langBar = (
    <div className="cook-lang" role="group" aria-label="Language">
      {(['en', 'hi', 'ta'] as Lang[]).map((l) => (
        <button key={l} lang={l} aria-pressed={lang === l} onClick={() => setLang(l)}>{LANG_NAMES[l]}</button>
      ))}
    </div>
  )

  if (!started) {
    const named = recipe.allergens.map((a) =>
      `${a.allergen} (${a.ingredient_ids.map((x) => byId.get(x)?.name).join(', ')})`).join(', ')
    return (
      <main className="cook cook-intro">
        {langBar}
        <h1>{recipe.title}</h1>
        {recipe.allergens.length > 0 && (
          <section className="allergy">
            <p className="allergy-q">{t(lang, 'allergyQ')} {named}?</p>
            <div className="yes-no">
              <button aria-pressed={saved.allergic === true} onClick={() => update({ allergic: true })}>{t(lang, 'yes')}</button>
              <button aria-pressed={saved.allergic === false} onClick={() => update({ allergic: false })}>{t(lang, 'no')}</button>
            </div>
            {saved.allergic && <p className="allergy-note">{t(lang, 'allergyNote')}</p>}
            {saved.allergic && <SafeSwaps recipe={recipe} lang={lang} />}
          </section>
        )}
        <button className="btn-primary btn-huge" onClick={() => setStarted(true)}>
          {saved.step > 0 && saved.step < steps.length ? `${t(lang, 'startCooking')} (${t(lang, 'step')} ${saved.step + 1})` : t(lang, 'startCooking')}
        </button>
      </main>
    )
  }

  if (!step || saved.step >= steps.length) {
    return (
      <main className="cook cook-end">
        <h1>{t(lang, 'servedWarm')}</h1>
        <CookFeedback recipe={recipe} />
        <CookTimers timers={saved.timers} now={now} lang={lang} onChange={(timers) => update({ timers })} />
        <button className="btn-huge" onClick={() => go(steps.length - 1)}>{t(lang, 'back')}</button>
        <Link className="btn-link" to={`/recipe/${id}`}>{recipe.title}</Link>
      </main>
    )
  }

  const whistle = step.cues.find((c) => c.kind === 'whistle' && c.count)
  return (
    <main className="cook cook-step">
      <header className="cook-top">
        {langBar}
        {Recognition && <button className={`mic${listening ? ' is-on' : ''}`} aria-pressed={voice} onClick={() => setVoice(!voice)}
          title={listening ? t(lang, 'voiceOn') : t(lang, 'voiceOff')}>
          <span className="mic-dot" aria-hidden />{listening ? t(lang, 'voiceOn') : t(lang, 'voiceOff')}
        </button>}
      </header>

      <ol className="kolam" aria-label={`${t(lang, 'step')} ${i + 1} ${t(lang, 'of')} ${steps.length}`}>
        {steps.map((s, n) => <li key={s.id} className={n < i ? 'done' : n === i ? 'now' : ''} />)}
      </ol>
      <p className="cook-num">{t(lang, 'step')} {i + 1} <span>{t(lang, 'of')} {steps.length}</span></p>
      {step.imageUrl && <img className="cook-img" src={step.imageUrl} alt="" width={480} height={270} />}
      <h1 className="cook-text" lang={lang}>{textIn(step, lang)}</h1>
      {lang === 'ta' && <p className="cook-note">{t(lang, 'noTamilVoice')}</p>}

      {step.safety.map((s) => <p key={s} className="safety" role="alert">⚠ {s}</p>)}

      {step.cues.length > 0 && (
        <ul className="cues">
          {step.cues.filter((c) => c.kind !== 'whistle').map((c) => (
            <li key={c.text_en} className={`cue cue-${c.kind}`}>{textIn(c, lang)}</li>
          ))}
        </ul>
      )}
      {whistle && <CookWhistle key={step.id} target={whistle.count!} lang={lang} />}
      {step.duration_min && (
        <button className="timer-start" onClick={startTimer}>⏱ {t(lang, 'startTimer')}: {step.duration_min} min</button>
      )}

      {step.ingredient_ids.length > 0 && (
        <section className="cook-ings">
          <h2>{t(lang, 'youNeed')}</h2>
          <ul>
            {step.ingredient_ids.map((x) => byId.get(x)).filter((x): x is Ingredient => !!x).map((x) => (
              <IngredientRow key={x.id} ing={x} lang={lang} warn={!!saved.allergic && x.allergens.length > 0} />
            ))}
          </ul>
        </section>
      )}

      <div className="cook-dock">
        {checkin && <CookCheckin step={step} recipeId={id} lang={lang} phase={checkin} cues={checkCues.map((c) => textIn(c, lang))}
          onYes={() => go(i + 1)} onNotYet={() => setCheckin('wait')} />}
        <CookTimers timers={saved.timers} now={now} lang={lang} onChange={(timers) => update({ timers })} />
        <nav className="cook-nav">
          <button onClick={() => go(i - 1)} disabled={i === 0}>{t(lang, 'back')}</button>
          <button onClick={readAloud} disabled={lang === 'ta'} aria-label={t(lang, 'readAloud')}>🔊</button>
          <button className="btn-primary" onClick={next}>{i === steps.length - 1 ? t(lang, 'done') : t(lang, 'next')}</button>
        </nav>
      </div>
    </main>
  )
}

const metric = (a: Amount) => {
  if (a.metric_min === null || !a.metric_unit) return null
  const big = (a.metric_max ?? a.metric_min) >= 1000
  const f = (n: number) => (big ? +(n / 1000).toFixed(2) : Math.round(n))
  const unit = big ? (a.metric_unit === 'g' ? 'kg' : 'l') : a.metric_unit
  const lo = f(a.metric_min), hi = f(a.metric_max ?? a.metric_min)
  return lo === hi ? `${lo} ${unit}` : `${lo}–${hi} ${unit}`
}
const household = (a: Amount) =>
  a.phrase ?? (a.min !== null ? `${a.min}${a.max !== a.min ? `–${a.max}` : ''} ${a.unit ?? ''}` : '')

function IngredientRow({ ing, lang, warn }: { ing: Ingredient; lang: Lang; warn: boolean }) {
  const m = metric(ing.amount)
  return (
    <li className={warn ? 'is-allergen' : ''}>
      <span className="ing-name">{ing.name}{ing.local_names[0] && <small> {ing.local_names[0]}</small>}</span>
      <span className="ing-amt">
        {household(ing.amount)}{m && <small>{m}</small>}
        {ing.amount.to_taste && <small>{t(lang, 'toTaste')}</small>}
      </span>
      {warn && <span className="ing-warn">⚠ {t(lang, 'allergen')}: {ing.allergens.join(', ')}</span>}
    </li>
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
    setReply(await api.chat(recipeId, q, step.id, lang).catch((e: Error) => ({ answer: e.message, citations: [], safety: [] })))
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
      {phase === 'wait' && (
        <>
          <p className="checkin-wait">{t(lang, 'waitMore')}</p>
          <form className="checkin-ask" onSubmit={(e) => { e.preventDefault(); if (q.trim()) void ask() }}>
            <input value={q} onChange={(e) => setQ(e.target.value)} placeholder={t(lang, 'askQuestion')} aria-label={t(lang, 'askQuestion')} />
            <button disabled={busy || !q.trim()}>{t(lang, 'ask')}</button>
          </form>
          {reply && <p className="checkin-reply">{reply.answer}{reply.safety.map((s) => <strong key={s}> ⚠ {s}</strong>)}</p>}
        </>
      )}
    </section>
  )
}

// Continuous browser speech recognition; restarts itself when the browser ends a session.
interface Rec { lang: string; continuous: boolean; interimResults: boolean; start(): void; abort(): void
  onresult: ((e: { resultIndex: number; results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal: boolean }> }) => void) | null
  onend: (() => void) | null; onerror: ((e: { error: string }) => void) | null }
const SR = (window as unknown as { SpeechRecognition?: new () => Rec; webkitSpeechRecognition?: new () => Rec })
const Recognition = SR.SpeechRecognition ?? SR.webkitSpeechRecognition

function useCommands(on: boolean, lang: Lang, onCommand: (c: Command) => void): boolean {
  const [active, setActive] = useState(false)
  const handler = useRef(onCommand)
  useEffect(() => { handler.current = onCommand })
  useEffect(() => {
    if (!on || !Recognition) return
    let live = true
    const r = new Recognition()
    r.lang = { en: 'en-IN', hi: 'hi-IN', ta: 'ta-IN' }[lang]
    r.continuous = true
    r.interimResults = false
    r.onresult = (e) => {
      for (let k = e.resultIndex; k < e.results.length; k++) {
        const c = e.results[k].isFinal && matchCommand(e.results[k][0].transcript)
        if (c) handler.current(c)
      }
    }
    r.onerror = (e) => { if (e.error === 'not-allowed' || e.error === 'service-not-allowed') live = false }
    r.onend = () => { if (live) r.start(); else setActive(false) }
    r.start()
    setActive(true)
    return () => { live = false; r.abort(); setActive(false) }
  }, [on, lang])
  return active
}
