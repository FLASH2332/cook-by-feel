import { useState } from 'react'
import type { CueKind, Lang, Step } from '../types'
import { AiLabel } from './AiLabel'
import { Uncertain } from './Uncertain'
import { isTranslated } from '../lib/disclosure'
import { useElder } from '../lib/elder'
import { stepUncertainties } from '../lib/uncertainty'
import { useProof } from '../lib/useProof'
import { clock, stepText } from './format'
import { StepYours } from './Yours'
import { ClipPlayer } from './ClipPlayer'

const CUE_ICON: Record<CueKind, string> = { look: '👁', sound: '👂', smell: '👃', touch: '✋', whistle: '📯', time: '⏱' }

export function Steps({ steps, lang, active, play, videoUrl = null }:
  { steps: Step[]; lang: Lang; active: string | null; play: (s: Step) => void; videoUrl?: string | null }) {
  const proof = useProof()
  const [elder] = useElder()
  const [pos, setAt] = useState(0) // elder mode: one step per screen
  const at = Math.min(pos, steps.length - 1)
  const shown = elder ? [at] : steps.map((_, n) => n)
  return (<>
    <ol className="steps">
      {shown.map((n) => { const s = steps[n]; return (
        <li key={s.id} className={`step ${active === s.id ? 'step-active' : ''}${proof?.selected?.id === s.id ? ' is-selected' : ''}`}
          onClick={(e) => {
            proof?.select({ kind: 'step', id: s.id })
            if (proof?.enabled && !(e.target as HTMLElement).closest('button, a, input, video')) play(s)
          }}>
          <button className="step-play" onClick={() => play(s)} aria-label={`Play step ${n + 1} in the video`}>
            <span className="step-n">{n + 1}</span>
            <span className="step-time">{clock(s.start_s)}</span>
          </button>
          <div className="step-body">
            {videoUrl && !proof?.enabled ? <ClipPlayer src={videoUrl} start={s.start_s} end={s.end_s} poster={s.imageUrl} label={`Watch this step · ${clock(s.start_s)}`} />
              : s.imageUrl && <img className="step-img" src={s.imageUrl} alt="" loading="lazy" width={480} height={270} />}
            {s.imageUrl && <AiLabel kind="frame" lang={lang} />}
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
