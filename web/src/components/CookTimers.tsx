// Running timers, always on screen while cooking, whichever step they were started on.
// Times come from the wall clock (lib/timers).
import type { CookAction } from '../lib/cookActions'
import type { CookTimer } from '../lib/cookState'
import { t } from '../lib/i18n'
import { clock, timerLeft } from '../lib/timers'
import type { Lang } from '../types'

export default function CookTimers({ timers, now, lang, stepOf, here, run, goTo }: {
  timers: CookTimer[]; now: number; lang: Lang; stepOf: (stepId: string | null) => number; here: number
  run: (a: CookAction) => void; goTo: (n: number) => void
}) {
  if (!timers.length) return null
  const op = (name: string, o: 'pause' | 'resume' | 'reset' | 'cancel') => run({ type: 'timer', op: o, name })
  return (
    <ul className="timers" aria-label="Timers">
      {timers.map((x) => {
        const left = timerLeft(x, now)
        const n = stepOf(x.step_id)
        return (
          <li key={x.id} className={`timer${left === 0 ? ' is-up' : ''}${x.pausedAt ? ' is-paused' : ''}`}>
            <span className="timer-label">{x.label}
              {n > 0 && n !== here && <button className="timer-where" onClick={() => goTo(n)}>{t(lang, 'step')} {n}{x.dish ? ` · ${x.dish}` : ''} →</button>}
            </span>
            <span className="timer-clock" role="timer">{left === 0 ? t(lang, 'timeUp') : clock(left)}</span>
            <span className="timer-btns">
              {left > 0 && (x.pausedAt
                ? <button onClick={() => op(x.label, 'resume')}>{t(lang, 'resume')}</button>
                : <button onClick={() => op(x.label, 'pause')}>{t(lang, 'pause')}</button>)}
              <button onClick={() => op(x.label, 'reset')}>{t(lang, 'reset')}</button>
              <button onClick={() => op(x.label, 'cancel')} aria-label="Remove timer">✕</button>
            </span>
          </li>
        )
      })}
    </ul>
  )
}
