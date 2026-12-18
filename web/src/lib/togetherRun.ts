// Cooking several dishes together, live: re-schedule the remaining work from now when the cook drifts.
//
// Right-shift rescheduling on the plan's own order (a forward serial schedule-generation scheme): what is
// done stays done; what is running keeps its timer; every remaining part is placed at the earliest time that
// is (a) not before now and not before its planned start (so being on time keeps the just-in-time plan),
// (b) after the previous step of its dish, (c) for a step with prep ahead, lead time after that prep,
// (d) within the kitchen's burners and cookers and (e) when its helper's hands are free. Parts of a split step
// (put it on the cooker → whistles → pressure drop → mash) stay back to back. Pure: Cook calls it every tick.
import type { Equipment, Resource } from '../types'
import type { PlanStep, TogetherCookPlan as CookPlan } from './planParam'
import { EQUIPMENT, fits } from './together'

export interface Progress {
  done: Record<string, string>      // item id → ISO time it was finished
  started: Record<string, string>   // item id → ISO time it was started (not finished yet)
}
export type Status = 'done' | 'running' | 'now' | 'later'
export interface RunItem extends PlanStep { start: number; end: number; status: Status; left_min: number }
export interface DishProjection { dish_id: string; dish: string; planned_ready: number; ready: number; late_min: number }
export interface Drift { id: string; label: string; over_min: number }
export interface Replan {
  items: RunItem[]            // every not-done item, by start
  now: RunItem[]              // hands-on: under way or due now
  cooking: RunItem[]          // passive parts going on now (timers), left_min to go
  next: RunItem | null        // the next hands-on part after `now`
  dishes: DishProjection[]
  finish: number              // ms: when the last dish is ready
  late_min: number            // > 0: the food will be late for serving
  behind_min: number          // vs the plan's own finish (< 0: ahead)
  drift: Drift[]              // hands-on parts overrunning or not started DRIFT_MIN past plan: the reason to replan
  suggestions: string[]
}

export const DRIFT_MIN = 5         // a part this far past its planned end (or start) counts as drift
export const GRACE_MIN = 2         // an overrunning hands-on part is assumed to need this much longer
const KEEP_WARM_MIN = 15
export const ON_PLAN_MIN = 60
const OPTIONAL = /garnish|cashew|decorat|sprinkle|coriander|curry leaves|pour over/i
const MIN = 60000
const t = (iso: string) => new Date(iso).getTime()
const hm = (ms: number) => new Date(ms).toLocaleTimeString(undefined, { hour: 'numeric', minute: '2-digit' })

type Iv = [number, number]

export function replan(plan: CookPlan, progress: Progress, nowDate: Date, clock: (ms: number) => string = hm): Replan {
  const now = nowDate.getTime()
  const eq: Equipment = { ...EQUIPMENT, ...plan.equipment }
  const caps: Record<Resource, number> = { burner: eq.burners, cooker: eq.cookers }
  const used: Record<Resource, Iv[]> = { burner: [], cooker: [] }
  const busy = new Map<string, Iv[]>()
  const hands = (h: string) => busy.get(h) ?? (busy.set(h, []), busy.get(h)!)
  const seq = plan.sequence.map((s, n) => ({ s, n })).sort((a, b) => t(a.s.planned_start) - t(b.s.planned_start) || a.n - b.n).map((x) => x.s)
  const plannedEnd = (s: PlanStep) => t(s.planned_start) + s.minutes * MIN
  // prep ahead not marked and already past its planned time: assume it was done (people prep before opening the app)
  const isDone = (s: PlanStep) => s.id in progress.done || (s.kind === 'prep' && !(s.id in progress.started) && plannedEnd(s) <= now)

  // units: the parts of one split step, or one item
  const units: PlanStep[][] = []
  for (const s of seq) {
    const last = units.findLast((u) => u[0].dish_id === s.dish_id)
    if (s.split_of && last && last[0].split_of === s.split_of && s.kind !== 'prep') last.push(s)
    else units.push([s])
  }
  const out = new Map<string, RunItem>()
  const put = (s: PlanStep, start: number, end: number, status: Status) => {
    out.set(s.id, { ...s, start, end, status, left_min: Math.max(0, Math.ceil((end - Math.max(now, start)) / MIN)) })
    if (status === 'done') return
    for (const r of s.resource ?? []) used[r].push([start, end])
    if (!s.passive) hands(s.helper ?? '').push([start, end])
  }

  // 1. done parts, and units already under way: the rest of them follows on, passive parts run on their own
  const anchored = new Set<PlanStep[]>()
  const dishEnd = new Map<string, number>()      // a started hands-on part can't really be under way before its dish's previous part ends
  for (const u of units) {
    let chain: number | null = null
    for (const s of u) {
      if (isDone(s)) {
        const end = s.id in progress.done ? t(progress.done[s.id]) : plannedEnd(s)
        put(s, end - s.minutes * MIN, end, 'done'); chain = end; continue
      }
      if (s.id in progress.started) {
        const start = s.passive || s.kind === 'prep' ? t(progress.started[s.id]) : Math.max(t(progress.started[s.id]), dishEnd.get(s.dish_id) ?? 0)
        const due = start + s.minutes * MIN
        put(s, start, s.passive ? due : Math.max(due, now + (due <= now ? GRACE_MIN * MIN : 0)), start <= now ? 'running' : 'later')
      } else if (chain === null) break
      else if (s.passive) put(s, chain, chain + s.minutes * MIN, 'running')        // the cooker is on: it whistles anyway
      else { const start = Math.max(chain, now); put(s, start, start + s.minutes * MIN, start <= now ? 'now' : 'later') }
      chain = out.get(s.id)!.end
    }
    if (chain !== null) anchored.add(u)
    if (chain !== null && u[0].kind !== 'prep') dishEnd.set(u[0].dish_id, Math.max(dishEnd.get(u[0].dish_id) ?? 0, chain))
  }

  // 2. the rest, in plan order, as early as allowed
  const lastEnd = new Map<string, number>()      // dish → end of its latest placed part
  const readyBy = new Map<string, number>()       // `${dish}:${step}` → earliest start after its prep ahead
  for (const s of out.values()) if (s.kind !== 'prep') lastEnd.set(s.dish_id, Math.max(lastEnd.get(s.dish_id) ?? 0, s.end))
  for (const u of units) {
    const p = u[0]
    if (p.kind === 'prep' && p.for_step) {
      const prep = out.get(p.id)
      if (prep) readyBy.set(`${p.dish_id}:${p.for_step}`, prep.start + (p.lead_min ?? 0) * MIN)
    }
  }
  for (const u of units) {
    if (anchored.has(u)) continue
    const p = u[0]
    let lower = Math.max(now, t(p.planned_start), readyBy.get(`${p.dish_id}:${p.split_of ?? p.step_id}`) ?? 0)
    if (p.kind !== 'prep') lower = Math.max(lower, lastEnd.get(p.dish_id) ?? 0)
    const offs: [PlanStep, number, number][] = []
    let at = 0
    for (const s of u) { offs.push([s, at, at + s.minutes * MIN]); at += s.minutes * MIN }
    const need = (s: PlanStep): [Iv[], number][] =>
      [...(s.resource ?? []).map((r) => [used[r], caps[r]] as [Iv[], number]), ...(s.passive ? [] : [[hands(s.helper ?? ''), 1] as [Iv[], number]])]
    const cands = [lower, ...offs.flatMap(([s, a]) => need(s).flatMap(([iv]) => iv.map(([, b]) => b - a)))].filter((c) => c >= lower).sort((a, b) => a - b)
    const start = cands.find((c) => offs.every(([s, a, b]) => need(s).every(([iv, cap]) => fits(iv, cap, c + a, c + b))))!
    for (const [s, a, b] of offs) put(s, start + a, start + b, start + a <= now && !s.passive ? 'now' : 'later')
    if (p.kind === 'prep' && p.for_step) readyBy.set(`${p.dish_id}:${p.for_step}`, start + (p.lead_min ?? 0) * MIN)
    else lastEnd.set(p.dish_id, start + at)
  }

  // 3. projections, drift and suggestions
  const serve = t(plan.serve_at)
  const all = [...out.values()]
  const items = all.filter((s) => s.status !== 'done').sort((a, b) => a.start - b.start || a.end - b.end)
  const dishIds = [...new Set(seq.filter((s) => s.kind !== 'prep').map((s) => s.dish_id))]
  const dishes = dishIds.map((d) => {
    const mine = all.filter((s) => s.dish_id === d && s.kind !== 'prep')
    const ready = Math.max(...mine.map((s) => s.end))
    return { dish_id: d, dish: mine[0].dish, planned_ready: Math.max(...mine.map(plannedEnd)), ready, late_min: Math.round((ready - serve) / MIN) }
  })
  const finish = Math.max(...dishes.map((d) => d.ready))
  const lateMin = Math.max(0, Math.round((finish - serve) / MIN))
  const behind = Math.round((finish - Math.max(...dishes.map((d) => d.planned_ready))) / MIN)
  const nowItems = items.filter((s) => !s.passive && s.start <= now)
  const cooking = items.filter((s) => s.passive && s.status === 'running' && s.start <= now)
  const next = items.find((s) => !s.passive && s.start > now) ?? null
  const drift: Drift[] = []
  for (const s of items) {
    if (s.passive) continue   // a wait follows its hands-on start; a running one has its own timer
    const over = s.status === 'running' ? now - plannedEnd(s) : now - t(s.planned_start)
    if (over > DRIFT_MIN * MIN) drift.push({ id: s.id, label: s.label, over_min: Math.round(over / MIN) })
  }

  const suggestions: string[] = []
  const free = cooking.filter((c) => c.left_min > 0).sort((a, b) => b.left_min - a.left_min)[0]
  if (nowItems[0] && free) suggestions.push(`Do "${nowItems[0].label}" now while ${free.dish} ${free.resource?.length ? 'cooks' : 'waits'} (${free.left_min} min left).`)
  if (!nowItems.length && next && free) suggestions.push(`Hands free until ${clock(next.start)}: ${free.dish} has ${free.left_min} min to go. Next: ${next.label}.`)
  if (lateMin > 0) {
    suggestions.push(`You're ${lateMin} min behind serving time.`)
    const skip = items.filter((s) => !s.passive && s.status !== 'running' && OPTIONAL.test(s.label))
    if (skip.length) suggestions.push(`To catch up, skip or simplify: ${skip.map((s) => `"${s.label}" (${s.minutes} min)`).join(', ')}.`)
    const crew = plan.crew ?? []
    for (const s of items.filter((x) => !x.passive && x.status === 'later')) {
      const other = crew.find((h) => h.name !== s.helper && !(h.beginner && s.safety) &&
        fits(hands(h.name), 1, now, now + s.minutes * MIN))
      if (other && s.start - now >= DRIFT_MIN * MIN) {
        suggestions.push(`Ask ${other.name} to ${s.label.slice(s.dish.length + 2)} (${s.dish}) now: ${s.helper} can't get to it until ${clock(s.start)}.`)
        break
      }
    }
    const latest = dishes.reduce((a, b) => (b.ready > a.ready ? b : a))
    const early = dishes.filter((d) => d !== latest && d.ready <= latest.ready - 10 * MIN)
    if (early.length) suggestions.push(`Serve ${early.map((d) => d.dish).join(' and ')} first (ready by ${clock(Math.max(...early.map((d) => d.ready)))}); ${latest.dish} follows at ${clock(latest.ready)}.`)
  } else if (behind > DRIFT_MIN) suggestions.push(`${behind} min behind the plan, but still on time for serving.`)
  for (const d of dishes) {
    const wait = Math.round((Math.max(serve, finish) - d.ready) / MIN)
    if (wait >= KEEP_WARM_MIN && d.ready > now) suggestions.push(`${d.dish} will be ready ${wait} min before it's needed: keep it covered and warm.`)
  }
  return { items, now: nowItems, cooking, next, dishes, finish, late_min: lateMin, behind_min: behind, drift, suggestions }
}

// Progress as if the cook kept exactly to the plan until `now`: what a kitchen display shows before
// anyone marks anything (the Together page; Cook before the first tap).
export function onPlan(plan: CookPlan, now: Date): Progress {
  const p: Progress = { done: {}, started: {} }
  for (const s of plan.sequence) {
    const start = t(s.planned_start), end = start + s.minutes * MIN
    if (end <= now.getTime()) p.done[s.id] = new Date(end).toISOString()
    else if (start <= now.getTime()) p.started[s.id] = s.planned_start
  }
  return p
}

// Progress from the cook-along: this recipe's steps before the current one are done (their hands-on parts:
// passive parts after them run on their own from then), the current step started when the cook arrived on
// it (`stepAt`). Cook keeps no per-step times: the step just left ended at `stepAt`, unless it was planned
// more than ON_PLAN_MIN before that (a soak put on last night): then it is taken as done on plan. Other recipes' items are assumed on plan (their helpers aren't on this phone).
export function cookProgress(plan: CookPlan, recipeId: string, doneSteps: string[], current: string | null, stepAt: number,
  now: Date): Progress {
  const others = onPlan({ ...plan, sequence: plan.sequence.filter((s) => s.recipe_id !== recipeId) }, now)
  const p: Progress = { done: { ...others.done }, started: { ...others.started } }
  const mine = plan.sequence.filter((s) => s.recipe_id === recipeId && s.kind !== 'prep')
  const last = doneSteps.at(-1)
  const planEnd = (s: PlanStep) => t(s.planned_start) + s.minutes * MIN
  for (const s of mine) {
    const step = s.split_of ?? s.step_id
    if (doneSteps.includes(step) && !s.passive)
      p.done[s.id] = new Date(step === last && stepAt - planEnd(s) < ON_PLAN_MIN * MIN ? Math.min(stepAt, now.getTime()) : planEnd(s)).toISOString()
  }
  const first = mine.find((s) => (s.split_of ?? s.step_id) === current)
  if (first) p.started[first.id] = new Date(stepAt).toISOString()
  return p
}
