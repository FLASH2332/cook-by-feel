// The sous-chef inside Cook: mic toggle (always listening), push-to-talk, typing, what it heard and said, alerts,
// and "do it anyway?" when time held something back. The agent itself is lib/sousChef/agent.ts.
import { useContext, useEffect, useReducer, useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { api } from '../api'
import { CookControllerContext } from '../lib/cookController'
import { forDish } from '../lib/dishes'
import { SousChef } from '../lib/sousChef/agent'
import { Recognition, listenOnce, useListening } from '../lib/sousChef/listen'
import type { PaceStep } from '../lib/sousChef/pace'
import type { Lang } from '../types'
import './SousChef.css'

const L = {
  title: ['Sous-chef', 'सहायक', 'உதவியாளர்'],
  on: ['Listening', 'सुन रही हूँ', 'கேட்கிறேன்'],
  off: ['Mic off', 'माइक बंद', 'மைக் அணைப்பு'],
  hold: ['Hold to talk', 'दबाकर बोलें', 'அழுத்திப் பேசுங்கள்'],
  type: ['Say or type: "pause the dal timer"', 'बोलें या लिखें: "दाल का टाइमर रोको"', 'சொல்லுங்கள் அல்லது எழுதுங்கள்: "டைமர் நிறுத்து"'],
  send: ['Send', 'भेजें', 'அனுப்பு'],
  anyway: ['Do it anyway', 'फिर भी करें', 'அப்படியும் செய்'],
  keep: ['Leave it', 'रहने दें', 'விடு'],
  thinking: ['Thinking…', 'सोच रही हूँ…', 'யோசிக்கிறேன்…'],
  notForMe: ['not for me', 'मेरे लिए नहीं', 'எனக்கு அல்ல'],
  readyBy: ['Ready by', 'तैयार', 'தயார்'],
  hint: ['Try: "show ingredients", "start a 5 minute timer for rice", "guests at 7".',
    'कहें: "सामान दिखाओ", "पाँच मिनट का टाइमर", "मेहमान 7 बजे"।',
    'சொல்லுங்கள்: "பொருட்கள் காட்டு", "5 நிமிடம் டைமர்", "விருந்தினர் 7 மணிக்கு".'],
} satisfies Record<string, [string, string, string]>
const tr = (lang: Lang, k: keyof typeof L) => L[k][{ en: 0, hi: 1, ta: 2 }[lang]]

export function SousChefSlot() {
  const controller = useContext(CookControllerContext)
  const dish = useSearchParams()[0].get('dish')
  const [, render] = useReducer((n: number) => n + 1, 0)
  const [mic, setMic] = useState(false)
  const [talking, setTalking] = useState<null | (() => void)>(null)
  const [typed, setTyped] = useState('')
  const steps = useRef<PaceStep[]>([])
  const ctl = useRef(controller)
  useEffect(() => { ctl.current = controller })
  const [a] = useState(() => new SousChef({
    controller: () => ctl.current!, steps: () => steps.current, dish, onChange: render,
    assist: (req) => api.assist(req.state.recipe_id, req),
  }))
  const recipeId = controller?.state().recipe_id
  const lang = controller?.state().lang ?? 'en'

  useEffect(() => {
    if (recipeId) void api.getRecipe(recipeId).then((r) => { if (r.recipe) steps.current = forDish(r.recipe, dish).steps })
  }, [recipeId, dish])
  useEffect(() => {
    if (!controller) return
    const h = setInterval(() => a.tick(), 1000)
    return () => clearInterval(h)
  }, [controller, a])
  const [listening, hearing] = useListening(mic && !talking, lang, (t) => void a.hear(t))

  if (!controller) return null
  const pushToTalk = () => setTalking(() => listenOnce(lang, (t) => void a.hear(t, true), () => setTalking(null)))
  // Alerts already show as Cook's banners; here only the conversation.
  const recent = a.log.filter((e) => !e.level).slice(-4)

  return (
    <section className="sous" aria-label={tr(lang, 'title')}>
      <div className="sous-bar">
        <span className="sous-name">{tr(lang, 'title')}
          {a.deadline && <small>{tr(lang, 'readyBy')} {new Date(a.deadline).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</small>}
        </span>
        {Recognition && <>
          <button className={`sous-mic${listening ? ' is-on' : ''}${hearing ? ' is-hearing' : ''}`} aria-pressed={mic} onClick={() => setMic(!mic)}>
            <span className="sous-dot" aria-hidden />{listening ? tr(lang, 'on') : tr(lang, 'off')}
          </button>
          <button className={`sous-ptt${talking ? ' is-on' : ''}`} onPointerDown={pushToTalk} onPointerUp={() => talking?.()}
            aria-label={tr(lang, 'hold')}>🎙</button>
        </>}
      </div>

      <ol className="sous-log" aria-live="polite">
        {recent.length === 0 && <li className="sous-hint">{tr(lang, 'hint')}</li>}
        {recent.map((e) => (
          <li key={e.id} className={`sous-${e.who}${e.level ? ` sous-${e.level}` : ''}${e.ignored ? ' sous-ignored' : ''}`}>
            {e.text}{e.ignored && <small> · {tr(lang, 'notForMe')}</small>}
          </li>
        ))}
        {a.busy && <li className="sous-chef sous-busy">{tr(lang, 'thinking')}</li>}
      </ol>

      {a.held && (
        <div className="sous-held" role="alertdialog">
          <button className="btn-primary" onClick={() => a.confirm()}>{tr(lang, 'anyway')}</button>
          <button onClick={() => a.dismiss()}>{tr(lang, 'keep')}</button>
        </div>
      )}

      <form className="sous-type" onSubmit={(e) => { e.preventDefault(); void a.hear(typed, true); setTyped('') }}>
        <input value={typed} onChange={(e) => setTyped(e.target.value)} placeholder={tr(lang, 'type')} aria-label={tr(lang, 'type')} lang={lang} />
        <button disabled={!typed.trim()}>{tr(lang, 'send')}</button>
      </form>
    </section>
  )
}

export default SousChefSlot
