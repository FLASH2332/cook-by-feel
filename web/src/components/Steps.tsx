import { useState } from 'react'
import type { CueKind, Lang, Step } from '../types'
import { AiLabel } from './AiLabel'
import { Uncertain } from './Uncertain'
import { isTranslated } from '../lib/disclosure'
import { useElder } from '../lib/elder'
import { stepUncertainties } from '../lib/uncertainty'
import { clock, stepText } from './format'
import { StepYours } from './Yours'

const CUE_ICON: Record<CueKind, string> = { look: '👁', sound: '👂', smell: '👃', touch: '✋', whistle: '📯', time: '⏱' }

export function Steps({ steps, lang, active, play }:
  { steps: Step[]; lang: Lang; active: string | null; play: (s: Step) => void }) {
  const [elder] = useElder()
  const [pos, setAt] = useState(0) // elder mode: one step per screen
  const at = Math.min(pos, steps.length - 1)
  const shown = elder ? [at] : steps.map((_, n) => n)
  return (<>
    <ol className="steps">
      {shown.map((n) => { const s = steps[n]; return (
        <li key={s.id} className={`step ${active === s.id ? 'step-active' : ''}`}>
          <button className="step-play" onClick={() => play(s)} aria-label={`Play step ${n + 1} in the video`}>
            <span className="step-n">{n + 1}</span>
            <span className="step-time">{clock(s.start_s)}</span>
          </button>
          <div className="step-body">
            <p className="step-text" lang={lang}>{stepText(s, lang)}{isTranslated(s, lang) && <> <AiLabel kind="translation" lang={lang} /></>}</p>
            {s.quote && <p className="quote" lang="ta">“{s.quote}”</p>}
            <p className="step-meta">
              {s.duration_min !== null && (
                <span className="chip">⏱ {s.duration_min} min{s.duration_source && <em>{s.duration_source === 'said' ? 'said' : 'from video'}</em>}</span>
              )}
              {s.cues.map((c, i) => (
                <span key={i} className="chip chip-plain" lang={lang}>
                  <span aria-hidden>{CUE_ICON[c.kind]}</span>
                  {c.kind === 'whistle' && c.count !== null ? `${c.count} whistles` : stepText(c, lang)}
                </span>
              ))}
            </p>
            <Uncertain items={stepUncertainties(s)} lang={lang} />
            {s.safety.map((w) => <p key={w} className="safety">⚠ {w}</p>)}
            <StepYours key={lang + stepText(s, lang)} s={s} lang={lang} />
          </div>
          {s.imageUrl && <button className="step-pic" onClick={() => play(s)} aria-label={`Play step ${n + 1} in the video`}><img src={s.imageUrl} alt="" loading="lazy" width={480} height={270} /></button>}
        </li>
      ) })}
    </ol>
    {elder && (
      <nav className="steps-pager" aria-label="Steps">
        <button onClick={() => setAt(at - 1)} disabled={at === 0}>Back</button>
        <span>{at + 1} / {steps.length}</span>
        <button className="btn-primary" onClick={() => setAt(at + 1)} disabled={at === steps.length - 1}>Next</button>
      </nav>
    )}
  </>)
}
