import type { CueKind, Lang, Step } from '../types'
import { clock, stepText } from './format'
import { StepYours } from './Yours'
import { ClipPlayer } from './ClipPlayer'

const CUE_ICON: Record<CueKind, string> = { look: '👁', sound: '👂', smell: '👃', touch: '✋', whistle: '📯', time: '⏱' }
const FLAG_LABEL: Record<string, string> = {
  quote_unverified: 'quote not found in the audio',
  bad_timestamp: 'video time may be off',
}

export function Steps({ steps, lang, active, play, videoUrl = null }:
  { steps: Step[]; lang: Lang; active: string | null; play: (s: Step) => void; videoUrl?: string | null }) {
  return (
    <ol className="steps">
      {steps.map((s, n) => (
        <li key={s.id} className={`step ${active === s.id ? 'step-active' : ''}`}>
          <button className="step-play" onClick={() => play(s)} aria-label={`Play step ${n + 1} in the video`}>
            <span className="step-n">{n + 1}</span>
            <span className="step-time">{clock(s.start_s)}</span>
          </button>
          <div className="step-body">
            {videoUrl ? <ClipPlayer src={videoUrl} start={s.start_s} end={s.end_s} poster={s.imageUrl} label={`Watch this step · ${clock(s.start_s)}`} />
              : s.imageUrl && <img className="step-img" src={s.imageUrl} alt="" loading="lazy" width={480} height={270} />}
            <p className="step-text" lang={lang}>{stepText(s, lang)}</p>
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
              {s.flags.map((f) => <span key={f} className="chip chip-plain flag">{FLAG_LABEL[f] ?? f.replace(/_/g, ' ')}</span>)}
            </p>
            {s.safety.map((w) => <p key={w} className="safety">⚠ {w}</p>)}
            <StepYours key={lang + stepText(s, lang)} s={s} lang={lang} />
          </div>
        </li>
      ))}
    </ol>
  )
}
