// Cook-along session as pure data: step order (optionally from a cooking plan), named timers that outlive
// their step, the CookAction reducer for the state parts, and the CookState the sous-chef reads. Pure: tested.
import type { CookAction, CookState } from './cookActions'
import { pause, reset, resume, timerLeft, type Timer } from './timers'
import type { CrewMember, Equipment, Lang, Recipe, Resource, Step, TogetherTimer } from '../types'

export type CookTimer = Timer & { step_id: string | null; dish: string | null } // label is the timer's name

export interface Session {
  v: 2
  step: number          // 0 = ingredients step, 1..n = recipe steps, n + 1 = the end screen
  allergic: boolean | null
  timers: CookTimer[]
  stepAt: number        // when the cook arrived on this step (ms)
  notes: string[]       // notes/questions kept for the family
  order?: string[]      // cooking several recipes at once: the steps' order as the live plan has it
  doneAt?: Record<string, number> // ... and when each step was finished (ms)
}

export interface PlanItem {
  step_id: string; dish: string; helper?: string; planned_start: string; passive: boolean
  // Cooking together (lib/planParam.ts, lib/togetherRun.ts): one entry per part of a split step, plus other
  // recipes' steps and prep-ahead items. Cook shows this recipe's steps once each; TogetherNow shows the rest.
  id?: string; recipe_id?: string; dish_id?: string; label?: string; minutes?: number
  kind?: 'step' | 'start' | 'wait' | 'finish' | 'prep'; resource?: Resource[]; timer?: TogetherTimer
  split_of?: string; safety?: boolean; for_step?: string; lead_min?: number
}
export interface CookPlan { sequence: PlanItem[]; serve_at: string; equipment?: Equipment; crew?: CrewMember[] }
export interface CookStep { step: Step; dish: string | null; plan: PlanItem | null }

export const freshSession = (now: number): Session => ({ v: 2, step: 0, allergic: null, timers: [], stepAt: now, notes: [] })

/** Saved progress from localStorage; v1 (no ingredients step) is moved one step on. */
export function loadSession(raw: string | null, now: number): Session {
  const s = JSON.parse(raw ?? 'null')
  if (!s) return freshSession(now)
  return s.v === 2 ? s : { ...freshSession(now), allergic: s.allergic, step: s.step + 1,
    timers: s.timers.map((x: Timer) => ({ ...x, step_id: null, dish: null })) }
}

export const decodePlan = (b64url: string): CookPlan =>
  JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(b64url.replace(/-/g, '+').replace(/_/g, '/')), (c) => c.charCodeAt(0))))
export const encodePlan = (p: CookPlan) =>
  btoa(String.fromCharCode(...new TextEncoder().encode(JSON.stringify(p)))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '')

/** Steps in cooking order: the plan's sequence first (steps of other recipes skipped), then any the plan left out. */
export function orderSteps(r: Recipe, plan: CookPlan | null, dishFilter: string | null): CookStep[] {
  const dishOf = (id: string) => (!dishFilter && (r.dishes?.length ?? 0) > 1 ? r.dishes!.find((d) => d.step_ids.includes(id))?.title ?? null : null)
  const byId = new Map(r.steps.map((s) => [s.id, s]))
  const planned = (plan?.sequence ?? []).filter((p, k, all) => byId.has(p.step_id) && (!p.recipe_id || p.recipe_id === r.id) &&
    all.findIndex((q) => q.step_id === p.step_id && q.recipe_id === p.recipe_id) === k) // a split step's first part
  const ids = new Set(planned.map((p) => p.step_id))
  return [...planned.map((p) => ({ step: byId.get(p.step_id)!, dish: p.dish, plan: p })),
    ...r.steps.filter((s) => !ids.has(s.id)).map((s) => ({ step: s, dish: dishOf(s.id), plan: null }))]
}

export const stepTimerName = (n: number, dish: string | null) => (dish ? `${dish}: step ${n}` : `Step ${n}`)

/** The timer an action means: by name (exact, then partial), else the step's own timer, else the only one. */
export function findTimer(timers: CookTimer[], name: string | undefined, own: string | null): CookTimer | undefined {
  const q = name?.trim().toLowerCase()
  if (q) return timers.find((x) => x.label.toLowerCase() === q) ?? timers.find((x) => x.label.toLowerCase().includes(q))
  return timers.find((x) => x.label === own) ?? (timers.length === 1 ? timers[0] : undefined)
}

const clampStep = (n: number, count: number) => Math.max(0, Math.min(count + 1, n))

export function cookReducer(s: Session, a: CookAction, steps: CookStep[], now: number): Session {
  if (a.type === 'goto_step') {
    const to = a.to === 'next' ? s.step + 1 : a.to === 'back' ? s.step - 1 : a.to === 'first' ? 1 : a.to === 'ingredients' ? 0 : a.to
    const step = clampStep(to, steps.length)
    return step === s.step ? s : { ...s, step, stepAt: now }
  }
  if (a.type === 'ask_paati_note') return { ...s, notes: [...s.notes, a.text] }
  if (a.type !== 'timer') return s

  // The step the timer belongs to: the one named by step_id, else the current one (none on the ingredients/end screens).
  const at = a.step_id ? steps.findIndex((x) => x.step.id === a.step_id) : s.step - 1
  const cs = steps[at] as CookStep | undefined
  const own = cs ? stepTimerName(at + 1, cs.dish) : null
  // Start never takes over another timer: only an exact name, or this step's own timer.
  const target = a.op === 'start' ? s.timers.find((x) => x.label.toLowerCase() === (a.name?.trim().toLowerCase() || own?.toLowerCase()))
    : findTimer(s.timers, a.name, own)
  const swap = (t: CookTimer | null) => ({ ...s, timers: s.timers.flatMap((x) => (x === target ? (t ? [t] : []) : [x])) })

  if (a.op === 'start') {
    if (!target) {
      const minutes = a.minutes ?? cs?.step.duration_min
      if (!minutes) return s
      return { ...s, timers: [...s.timers, { id: `${cs?.step.id ?? 'timer'}-${now}`, label: a.name?.trim() || own || 'Timer',
        durationMin: minutes, startedAt: now, pausedAt: null, alerted: false, step_id: cs?.step.id ?? null, dish: cs?.dish ?? null }] }
    }
    if (timerLeft(target, now) === 0) // finished: run it again (with a new length if one was said)
      return swap({ ...target, durationMin: a.minutes ?? target.durationMin, startedAt: now, pausedAt: null, alerted: false })
    return swap(resume(target, now)) // paused → resume; running → unchanged. Never silently reset.
  }
  if (!target) return s
  if (a.op === 'pause') return swap(pause(target, now))
  if (a.op === 'resume') return swap(resume(target, now))
  if (a.op === 'reset') return swap(reset(target, now))
  if (a.op === 'cancel') return swap(null)
  // add_time: on a finished timer, run `minutes` more from now; otherwise lengthen (or shorten) it.
  const m = a.minutes ?? 1
  if (timerLeft(target, now) === 0) return swap({ ...target, durationMin: m, startedAt: now, pausedAt: null, alerted: false })
  return swap({ ...target, durationMin: Math.max(0, target.durationMin + m) })
}

/** Plan timing: behind = how late the cook arrived on this step, or how far past its planned end they still are. */
export function timing(plan: CookPlan | null, steps: CookStep[], s: Session, now: number) {
  const cur = steps[s.step - 1]
  if (!plan || !cur?.plan) return { serve_at: plan?.serve_at ?? null, projected_finish: null, behind_s: 0 }
  const start = Date.parse(cur.plan.planned_start)
  const nextStart = steps.slice(s.step).find((x) => x.plan)?.plan!.planned_start
  const end = nextStart ? Date.parse(nextStart) : Date.parse(plan.serve_at)
  const behind_s = Math.max(0, Math.round(Math.max(s.stepAt - start, now - end) / 1000))
  return { serve_at: plan.serve_at, projected_finish: new Date(Date.parse(plan.serve_at) + behind_s * 1000).toISOString(), behind_s }
}

/** "replan": the rest of the sequence slides so the current step starts when the cook actually started it. */
export function replan(plan: CookPlan, steps: CookStep[], s: Session, now: number): CookPlan {
  const { behind_s } = timing(plan, steps, s, now)
  const rest = new Set(steps.slice(Math.max(0, s.step - 1)).map((x) => x.step.id))
  const shift = (iso: string) => new Date(Date.parse(iso) + behind_s * 1000).toISOString()
  return { serve_at: shift(plan.serve_at),
    sequence: plan.sequence.map((p) => (rest.has(p.step_id) ? { ...p, planned_start: shift(p.planned_start) } : p)) }
}

export function cookState(recipeId: string, lang: Lang, s: Session, steps: CookStep[], plan: CookPlan | null, now: number,
  text: (st: Step) => string, gather: string): CookState {
  const cur = steps[s.step - 1]
  return {
    recipe_id: recipeId, lang, step_index: s.step, step_count: steps.length,
    step_id: cur?.step.id ?? null,
    step_text: cur ? text(cur.step) : s.step === 0 ? gather : null,
    dish: cur?.dish ?? null,
    on_step_s: Math.max(0, Math.round((now - s.stepAt) / 1000)),
    expected_step_s: cur ? (cur.step.duration_min ? cur.step.duration_min * 60 : cur.step.end_s - cur.step.start_s) : null,
    timers: s.timers.map((x) => {
      const left = timerLeft(x, now)
      return { name: x.label, step_id: x.step_id, total_s: Math.round(x.durationMin * 60), remaining_s: left, running: !x.pausedAt && left > 0, done: left === 0 }
    }),
    now: new Date(now).toISOString(),
    ...timing(plan, steps, s, now),
  }
}
