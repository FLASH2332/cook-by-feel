// The cook-along's two help buttons, visible on every step: "How do I do this?" (pictures and a video for the step's
// technique or utensil) and "Check my dish" (a photo compared with Paati's frame). HelpSheets is mounted once in Cook
// and opens for the buttons and for the sous-chef's tools (lib/sousChef/help.ts).
import { useEffect, useState, type ReactNode } from 'react'
import { base64Of, toJpeg } from '../lib/photo'
import { helpTopics, onHelp, openHelp, type HelpRequest } from '../lib/sousChef/help'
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
  photo: ['Take or choose a photo', 'फ़ोटो लें या चुनें', 'புகைப்படம் எடுக்கவும்'],
  another: ['Take another photo', 'दूसरी फ़ोटो लें', 'மற்றொரு புகைப்படம்'],
  looking: ['Looking at your dish…', 'आपका व्यंजन देख रहे हैं…', 'உங்கள் உணவைப் பார்க்கிறேன்…'],
  yours: ['Yours', 'आपका', 'உங்களுடையது'],
  paati: ["Paati's frame", 'पाटी का फ्रेम', 'பாட்டியின் படம்'],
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

function Sheet({ title, onClose, lang, children }: { title: string; onClose: () => void; lang: Lang; children: ReactNode }) {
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

export function CheckDish({ recipeId, step, lang, onRescue }: { recipeId: string; step: Step | undefined; lang: Lang; onRescue: (problem: string) => void }) {
  const [photo, setPhoto] = useState<string | null>(null)
  const [result, setResult] = useState<DishCheck | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  async function pick(file: File | undefined) {
    if (!file) return
    setResult(null); setError(''); setBusy(true)
    try {
      const url = await toJpeg(file)
      setPhoto(url)
      setResult(await checkDish(recipeId, base64Of(url), step?.id ?? null, lang))
    } catch (e) { setError((e as Error).message) } finally { setBusy(false) }
  }
  return (
    <div className="check-dish">
      <p className="muted">{w(lang, 'intro')}</p>
      <label className="btn pantry-pick">
        {photo ? w(lang, 'another') : w(lang, 'photo')}
        <input type="file" accept="image/*" capture="environment" onChange={(e) => void pick(e.target.files?.[0])} hidden />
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
    ? <Sheet title={w(lang, 'check')} onClose={close} lang={lang}><CheckDish recipeId={recipeId} step={step} lang={lang} onRescue={(p) => { close(); onRescue(p) }} /></Sheet>
    : <Sheet title={w(lang, 'how')} onClose={close} lang={lang}><Look key={req.query} request={req} lang={lang} /></Sheet>
}
