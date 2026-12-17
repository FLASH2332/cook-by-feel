// Running timers, always on screen while cooking. Times come from the wall clock (lib/timers).
import { t } from '../lib/i18n'
import { clock, pause, reset, resume, timerLeft, type Timer } from '../lib/timers'
import type { Lang } from '../types'

export default function CookTimers({ timers, now, lang, onChange }: {
  timers: Timer[]; now: number; lang: Lang; onChange: (timers: Timer[]) => void
}) {
  if (!timers.length) return null
  const set = (id: string, f: (x: Timer) => Timer | null) =>
    onChange(timers.flatMap((x) => (x.id === id ? [f(x)].filter((y): y is Timer => !!y) : [x])))
  return (
    <ul className="timers" aria-label="Timers">
      {timers.map((x) => {
        const left = timerLeft(x, now)
        return (
          <li key={x.id} className={`timer${left === 0 ? ' is-up' : ''}${x.pausedAt ? ' is-paused' : ''}`}>
            <span className="timer-label">{x.label}</span>
            <span className="timer-clock" role="timer">{left === 0 ? t(lang, 'timeUp') : clock(left)}</span>
            <span className="timer-btns">
              {left > 0 && (x.pausedAt
                ? <button onClick={() => set(x.id, (y) => resume(y, Date.now()))}>{t(lang, 'resume')}</button>
                : <button onClick={() => set(x.id, (y) => pause(y, Date.now()))}>{t(lang, 'pause')}</button>)}
              <button onClick={() => set(x.id, (y) => reset(y, Date.now()))}>{t(lang, 'reset')}</button>
              <button onClick={() => set(x.id, () => null)} aria-label="Remove timer">✕</button>
            </span>
          </li>
        )
      })}
    </ul>
  )
}
