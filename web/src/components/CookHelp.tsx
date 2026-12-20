// The cook-along's two help buttons, visible on every step: "How do I do this?" (pictures and a video for the step's
// technique or utensil) and "Check my dish" (a photo compared with the cook's frame). HelpSheets is mounted once in Cook
// and opens for the buttons and for the sous-chef's tools (lib/sousChef/help.ts).
import { useEffect, useRef, useState, type ReactNode } from 'react'
import { base64Of, frameJpeg, toJpeg } from '../lib/photo'
import { camera, helpTopics, onHelp, openHelp, type HelpRequest } from '../lib/sousChef/help'
import { checkDish, type DishCheck } from '../services/agentTools'
import type { Lang, Step, Utensil } from '../types'
import { AiLabel } from './AiLabel'
import { ReferenceView } from './References'
import './Looks.css'

const L = {
  how: ['How do I do this?', 'यह कैसे करें?', 'இதை எப்படி செய்வது?'],
  check: ['Check my dish', 'मेरा व्यंजन जाँचें', 'என் உணவைச் சரிபார்'],
  close: ['Close', 'बंद करें', 'மூடு'],
  show: ['Show', 'दिखाएँ', 'காட்டு'],
  topic: ['What to look up', 'क्या खोजें', 'எதைத் தேட'],
  photo: ['Choose a photo', 'फ़ोटो चुनें', 'படத்தைத் தேர்ந்தெடுக்கவும்'],
  cam: ['Open the camera', 'कैमरा खोलें', 'கேமராவைத் திற'],
  camOff: ['Close the camera', 'कैमरा बंद करें', 'கேமராவை மூடு'],
  snap: ['Take the photo', 'फ़ोटो लें', 'படம் எடு'],
  noCam: ['The camera could not be opened. Choose a photo instead.', 'कैमरा नहीं खुला। फ़ोटो चुनें।', 'கேமரா திறக்கவில்லை. படத்தைத் தேர்ந்தெடுக்கவும்.'],
  another: ['Choose another photo', 'दूसरी फ़ोटो चुनें', 'மற்றொரு படத்தைத் தேர்ந்தெடுக்கவும்'],
  looking: ['Looking at your dish…', 'आपका व्यंजन देख रहे हैं…', 'உங்கள் உணவைப் பார்க்கிறேன்…'],
  yours: ['Yours', 'आपका', 'உங்களுடையது'],
  paati: ['The video', 'वीडियो', 'வீடியோ'],
  next: ['What to do next', 'आगे क्या करें', 'அடுத்து என்ன'],
  fix: ['Fix this problem', 'यह समस्या ठीक करें', 'இந்தச் சிக்கலைச் சரிசெய்'],
  intro: ['Take a photo of the pot or plate and I will compare it with this step. I can judge looks only.',
    'बर्तन या प्लेट की फ़ोटो लें; मैं इस चरण से मिलाऊँगी। मैं सिर्फ़ दिखावट देख सकती हूँ।',
    'பாத்திரம் அல்லது தட்டின் படம் எடுங்கள்; இந்தப் படியுடன் ஒப்பிடுவேன். தோற்றத்தை மட்டுமே பார்க்க முடியும்.'],
} satisfies Record<string, [string, string, string]>
const w = (lang: Lang, k: keyof typeof L) => L[k][{ en: 0, hi: 1, ta: 2 }[lang]]
const VERDICT: Record<DishCheck['verdict'], [string, string, string]> = {
  looks_right: ['Looks right', 'ठीक दिख रहा है', 'சரியாக இருக்கிறது'],
  not_yet: ['Not yet', 'अभी नहीं', 'இன்னும் இல்லை'],
  problem: ['Something looks wrong', 'कुछ गड़बड़ दिखती है', 'ஏதோ தவறாகத் தெரிகிறது'],
  cant_tell: ["Can't tell from this photo", 'इस फ़ोटो से पता नहीं चलता', 'இந்தப் படத்திலிருந்து சொல்ல முடியவில்லை'],
}

export function HowButton({ step, utensils, lang }: { step: Pick<Step, 'text_en'>; utensils: Pick<Utensil, 'name'>[]; lang: Lang }) {
  return <button className="btn btn-quiet help-btn" onClick={() => {
    const topics = helpTopics(step, utensils)
    openHelp({ kind: 'reference', query: topics[0] ?? step.text_en, topics })
  }}>❓ {w(lang, 'how')}</button>
}

export const CheckButton = ({ lang }: { lang: Lang }) =>
  <button className="btn btn-quiet help-btn" onClick={() => openHelp({ kind: 'check' })}>📷 {w(lang, 'check')}</button>

export function Sheet({ title, onClose, lang, children }: { title: string; onClose: () => void; lang: Lang; children: ReactNode }) {
  return (
    <div className="sheet-bg" onClick={onClose}>
      <section className="sheet" role="dialog" aria-label={title} onClick={(e) => e.stopPropagation()}>
        <header><h2>{title}</h2><button onClick={onClose} aria-label={w(lang, 'close')}>✕</button></header>
        {children}
      </section>
    </div>
  )
}

function Look({ request, lang }: { request: Extract<HelpRequest, { kind: 'reference' }>; lang: Lang }) {
  const [q, setQ] = useState(request.query)
  const [typed, setTyped] = useState(request.query)
  return (
    <>
      {request.topics && request.topics.length > 1 && (
        <ul className="taplist" aria-label={w(lang, 'topic')}>
          {request.topics.map((t) => <li key={t}><button onClick={() => { setQ(t); setTyped(t) }}>{t}</button></li>)}
        </ul>)}
      <form className="looks" onSubmit={(e) => { e.preventDefault(); if (typed.trim()) setQ(typed.trim()) }}>
        <input value={typed} onChange={(e) => setTyped(e.target.value)} maxLength={80} aria-label={w(lang, 'topic')} lang={lang} />
        <button className="btn btn-quiet">{w(lang, 'show')}</button>
      </form>
      <ReferenceView key={q} q={q} kind="utensil" lang={lang} media={request.media} />
    </>
  )
}

/** The live camera view. While it is on, `camera.snap` lets the button and the sous-chef's take_photo tool use it. */
function Camera({ lang, judge }: { lang: Lang; judge: (jpeg: string) => Promise<string> }) {
  const video = useRef<HTMLVideoElement>(null)
  const latest = useRef(judge)
  useEffect(() => { latest.current = judge })
  const [ready, setReady] = useState(false)
  const [error, setError] = useState(false)
  useEffect(() => {
    let stream: MediaStream | null = null, live = true
    const start = async () => {
      stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment', width: { ideal: 1280 } } })
      if (!live) return stream.getTracks().forEach((t) => t.stop())
      video.current!.srcObject = stream
      await video.current!.play()
      if (!live) return
      camera.snap = () => latest.current(frameJpeg(video.current!))
      setReady(true)
    }
    start().catch(() => { if (live) { setError(true); camera.error = 'The camera could not be opened (not allowed, or none). The cook can choose a photo instead.' } })
    return () => { live = false; camera.snap = null; stream?.getTracks().forEach((t) => t.stop()) }
  }, [])
  if (error) return <p className="error" role="alert">{w(lang, 'noCam')}</p>
  return (
    <div className="dish-cam">
      <video ref={video} muted playsInline />
      <button className="btn-primary" disabled={!ready} onClick={() => void camera.snap?.()}>📸 {w(lang, 'snap')}</button>
    </div>
  )
}

export function CheckDish({ recipeId, step, lang, onRescue, live = false }: {
  recipeId: string; step: Step | undefined; lang: Lang; onRescue: (problem: string) => void; live?: boolean
}) {
  const [photo, setPhoto] = useState<string | null>(null)
  const [result, setResult] = useState<DishCheck | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  /** Judge a photo; the verdict in words, for the sous-chef. */
  async function judge(photoOf: () => string | Promise<string>): Promise<string> {
    setResult(null); setError(''); setBusy(true)
    try {
      const url = await photoOf()
      setPhoto(url)
      const r = await checkDish(recipeId, base64Of(url), step?.id ?? null, lang)
      setResult(r)
      return JSON.stringify({ verdict: r.verdict, see: r.see, compare: r.compare, advice: r.advice, problem: r.problem, warnings: r.warnings, limits: r.limits })
    } catch (e) {
      setError((e as Error).message)
      return `The photo could not be checked: ${(e as Error).message}`
    } finally { setBusy(false) }
  }
  return (
    <div className="check-dish">
      <p className="muted">{w(lang, 'intro')}</p>
      {live && <Camera lang={lang} judge={(jpeg) => judge(() => jpeg)} />}
      <button className="btn" aria-pressed={live} onClick={() => openHelp({ kind: 'check', camera: !live })}>📷 {w(lang, live ? 'camOff' : 'cam')}</button>
      <label className="btn btn-quiet pantry-pick">
        {photo ? w(lang, 'another') : w(lang, 'photo')}
        <input type="file" accept="image/*" onChange={(e) => { const f = e.target.files?.[0]; if (f) void judge(() => toJpeg(f)) }} hidden />
      </label>
      {busy && <p className="muted" role="status">{w(lang, 'looking')}</p>}
      {error && <p className="error" role="alert">{error}</p>}
      {photo && (
        <div className="dish-pair">
          <figure><img src={photo} alt={w(lang, 'yours')} /><figcaption>{w(lang, 'yours')}</figcaption></figure>
          {step?.imageUrl && <figure><img src={step.imageUrl} alt={w(lang, 'paati')} /><figcaption>{w(lang, 'paati')}</figcaption></figure>}
        </div>)}
      {result && (
        <div aria-live="polite">
          <p className={`dish-verdict is-${result.verdict}`}>{VERDICT[result.verdict][{ en: 0, hi: 1, ta: 2 }[lang]]} <AiLabel kind="dish" lang={lang} /></p>
          {result.see && <p>{result.see}</p>}
          {result.compare && <p>{result.compare}</p>}
          {result.advice && <p><b>{w(lang, 'next')}:</b> {result.advice}</p>}
          {result.warnings.map((x) => <p key={x} className="safety" role="alert">⚠ {x}</p>)}
          <p className="note">{result.limits}</p>
          {result.rescue && <button className="btn-primary" onClick={() => onRescue(result.problem ?? result.see)}>{w(lang, 'fix')}</button>}
        </div>)}
    </div>
  )
}

export function HelpSheets({ recipeId, step, lang, onRescue }: { recipeId: string; step: Step | undefined; lang: Lang; onRescue: (problem: string) => void }) {
  const [req, setReq] = useState<HelpRequest | null>(null)
  useEffect(() => onHelp(setReq), [])
  if (!req) return null
  const close = () => setReq(null)
  return req.kind === 'check'
    ? <Sheet title={w(lang, 'check')} onClose={close} lang={lang}><CheckDish live={req.camera} recipeId={recipeId} step={step} lang={lang} onRescue={(p) => { close(); onRescue(p) }} /></Sheet>
    : <Sheet title={w(lang, 'how')} onClose={close} lang={lang}><Look key={req.query} request={req} lang={lang} /></Sheet>
}
