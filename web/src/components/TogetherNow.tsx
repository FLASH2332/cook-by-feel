// "Now / Cooking / Next" for cooking several dishes together: what your hands do now (which dish), what is
// cooking on its own with how long to go, what comes next, and the live replan (projected finish, how late,
// suggestions). Pure view over togetherRun.replan; Cook.tsx mounts it with the ?plan= sequence and progress.
import { useEffect, useState } from 'react'
import type { TogetherCookPlan as CookPlan } from '../lib/planParam'
import { replan, type Progress, type Replan } from '../lib/togetherRun'
import './TogetherNow.css'

const hm = (ms: number) => new Date(ms).toLocaleTimeString(undefined, { hour: 'numeric', minute: '2-digit' })

interface Props {
  plan: CookPlan
  progress: Progress
  now?: Date                       // fixed clock (tests, screenshots); else it ticks every 20 s
  current?: string                 // the item id the cook-along is showing
  onReplan?: (r: Replan) => void   // called when the drift changes: Cook can speak the first suggestion
}

export default function TogetherNow({ plan, progress, now, current, onReplan }: Props) {
  const [tick, setTick] = useState(() => new Date())
  useEffect(() => {
    if (now) return
    const id = setInterval(() => setTick(new Date()), 20000)
    return () => clearInterval(id)
  }, [now])
  const r = replan(plan, progress, now ?? tick)
  const driftKey = r.drift.map((d) => d.id).join()
  useEffect(() => { if (driftKey) onReplan?.(r) }, [driftKey]) // eslint-disable-line react-hooks/exhaustive-deps
  const many = (plan.crew?.length ?? 1) > 1
  const who = (h?: string) => (many && h ? <b className="tn-who">{h}</b> : null)

  return (
    <section className="tn" aria-label="Cooking together: now and next">
      <p className={`tn-status ${r.late_min > 0 ? 'is-late' : 'is-ok'}`}>
        {r.late_min > 0 ? <>Food ready {hm(r.finish)}: <b>{r.late_min} min late</b></> : <>On time for {hm(new Date(plan.serve_at).getTime())}</>}
      </p>
      {r.drift[0] && <p className="tn-drift" role="status">Plan updated: “{r.drift[0].label}” is {r.drift[0].over_min} min behind.</p>}

      <h3>Now</h3>
      {r.now.length ? (
        <ul className="tn-list">
          {r.now.map((s) => <li key={s.id} className={s.id === current ? 'is-current' : ''}>{who(s.helper)}{s.label}</li>)}
        </ul>
      ) : <p className="muted tn-empty">Hands free{r.next ? ` until ${hm(r.next.start)}` : ''}.</p>}

      {r.cooking.length > 0 && (<>
        <h3>Cooking on its own</h3>
        <ul className="tn-list tn-cooking">
          {r.cooking.map((s) => (
            <li key={s.id}><span>{s.timer?.name ?? s.label}</span>
              <b className={s.left_min ? '' : 'is-due'}>{s.left_min ? `${s.left_min} min` : 'check it'}</b></li>
          ))}
        </ul>
      </>)}

      {r.next && (<>
        <h3>Next</h3>
        <p className="tn-next"><time>{hm(r.next.start)}</time> {who(r.next.helper)}{r.next.label}</p>
      </>)}

      <ul className="tn-dishes">
        {r.dishes.map((d) => (
          <li key={d.dish_id}>{d.dish} <b>{hm(d.ready)}</b>{d.late_min > 0 && <span className="tn-late"> +{d.late_min} min</span>}</li>
        ))}
      </ul>
      {r.suggestions.length > 0 && <ul className="tn-tips">{r.suggestions.slice(0, 4).map((s) => <li key={s}>{s}</li>)}</ul>}
    </section>
  )
}
