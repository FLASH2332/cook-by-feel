import { describe, expect, it } from 'vitest'
import { cookReducer, cookState, decodePlan, encodePlan, freshSession, loadSession, orderSteps, replan, timing, type CookPlan, type Session } from './cookState'
import { timerLeft } from './timers'
import { feast } from '../demo/feast'
import { pongal } from '../demo/pongal'

const steps = orderSteps(pongal, null, null)
const MIN = 60_000
const run = (s: Session, ...as: Parameters<typeof cookReducer>[1][]) => as.reduce((x, a) => cookReducer(x, a, steps, 0), s)
const at = (step: number): Session => ({ ...freshSession(0), step })
const timed = steps.findIndex((x) => x.step.duration_min) + 1

describe('goto_step', () => {
  it('moves, clamps to ingredients..end and restarts the step clock', () => {
    const s = at(2)
    expect(cookReducer(s, { type: 'goto_step', to: 'next' }, steps, 500)).toMatchObject({ step: 3, stepAt: 500 })
    expect(cookReducer(s, { type: 'goto_step', to: 'ingredients' }, steps, 0).step).toBe(0)
    expect(cookReducer(s, { type: 'goto_step', to: 'first' }, steps, 0).step).toBe(1)
    expect(cookReducer(s, { type: 'goto_step', to: 99 }, steps, 0).step).toBe(steps.length + 1)
    expect(cookReducer(at(0), { type: 'goto_step', to: 'back' }, steps, 0).step).toBe(0)
  })
})

describe('named timers', () => {
  it("start uses the step's duration, carries over steps, and never resets a running one", () => {
    let s = run(at(timed), { type: 'timer', op: 'start' })
    expect(s.timers).toHaveLength(1)
    expect(s.timers[0]).toMatchObject({ label: `Step ${timed}`, step_id: steps[timed - 1].step.id })
    s = cookReducer(s, { type: 'goto_step', to: timed + 2 }, steps, 0)
    expect(s.timers).toHaveLength(1)
    const again = cookReducer({ ...s, step: timed }, { type: 'timer', op: 'start' }, steps, 2 * MIN)
    expect(again.timers[0].startedAt).toBe(0)
  })
  it('start on a step without a timer creates a new one rather than resuming another step\'s', () => {
    let s = run(at(timed), { type: 'timer', op: 'start' })
    s = cookReducer({ ...s, step: timed + 1 }, { type: 'timer', op: 'start', minutes: 3 }, steps, 0)
    expect(s.timers.map((x) => x.label)).toEqual([`Step ${timed}`, `Step ${timed + 1}`])
  })
  it('works by name: start, pause, resume, add time, reset, cancel', () => {
    let s = run(at(1), { type: 'timer', op: 'start', name: 'dal', minutes: 10 }, { type: 'timer', op: 'start', name: 'rice soak', minutes: 30 })
    expect(s.timers.map((x) => x.label)).toEqual(['dal', 'rice soak'])
    s = cookReducer(s, { type: 'timer', op: 'pause', name: 'Dal' }, steps, 2 * MIN)
    expect(timerLeft(s.timers[0], 5 * MIN)).toBe(8 * 60)
    s = cookReducer(s, { type: 'timer', op: 'start', name: 'dal' }, steps, 5 * MIN) // paused → resumed, not reset
    expect(timerLeft(s.timers[0], 6 * MIN)).toBe(7 * 60)
    s = cookReducer(s, { type: 'timer', op: 'add_time', name: 'rice', minutes: 5 }, steps, 6 * MIN)
    expect(timerLeft(s.timers[1], 6 * MIN)).toBe(29 * 60)
    s = cookReducer(s, { type: 'timer', op: 'reset', name: 'dal' }, steps, 6 * MIN)
    expect(timerLeft(s.timers[0], 9 * MIN)).toBe(10 * 60)
    s = cookReducer(s, { type: 'timer', op: 'cancel', name: 'rice soak' }, steps, 6 * MIN)
    expect(s.timers.map((x) => x.label)).toEqual(['dal'])
  })
  it('without a name, acts on the only timer even from another step', () => {
    let s = run(at(1), { type: 'timer', op: 'start', name: 'dal', minutes: 10 })
    s = cookReducer({ ...s, step: 4 }, { type: 'timer', op: 'pause' }, steps, MIN)
    expect(s.timers[0].pausedAt).toBe(MIN)
  })
  it('a finished timer restarts on start, and add_time runs it again from now', () => {
    const s = run(at(1), { type: 'timer', op: 'start', name: 'dal', minutes: 1 })
    expect(timerLeft(cookReducer(s, { type: 'timer', op: 'add_time', name: 'dal', minutes: 2 }, steps, 10 * MIN).timers[0], 10 * MIN)).toBe(120)
    expect(timerLeft(cookReducer(s, { type: 'timer', op: 'start', name: 'dal' }, steps, 10 * MIN).timers[0], 10 * MIN)).toBe(60)
  })
  it('does nothing when no length is known', () => {
    expect(run(at(0), { type: 'timer', op: 'start', name: 'x' }).timers).toEqual([])
  })
})

describe('saved progress', () => {
  it('moves v1 progress one step on (the ingredients step is new)', () => {
    const old = JSON.stringify({ step: 2, allergic: true, timers: [] })
    expect(loadSession(old, 7)).toMatchObject({ v: 2, step: 3, allergic: true, stepAt: 7 })
    expect(loadSession(null, 7)).toEqual(freshSession(7))
  })
})

describe('plans', () => {
  const t0 = Date.parse('2026-12-18T08:00:00Z')
  const plan: CookPlan = { serve_at: '2026-12-18T09:00:00Z', sequence: [
    { step_id: 'm1', dish: 'Medu vadai', planned_start: '2026-12-18T08:00:00Z', passive: true },
    { step_id: 'v1', dish: 'Ven pongal', planned_start: '2026-12-18T08:10:00Z', passive: true },
    { step_id: 'nope', dish: 'Other recipe', planned_start: '2026-12-18T08:20:00Z', passive: false },
  ] }
  const ordered = orderSteps(feast, plan, null)
  it('orders steps by the sequence with dish labels, then the rest', () => {
    expect(ordered.slice(0, 2).map((x) => [x.step.id, x.dish])).toEqual([['m1', 'Medu vadai'], ['v1', 'Ven pongal']])
    expect(ordered).toHaveLength(feast.steps.length)
    expect(ordered[2].dish).toBe('Sakkarai pongal') // from recipe.dishes
  })
  it('round-trips through base64url, Tamil included', () => {
    const p = { ...plan, sequence: [{ ...plan.sequence[0], dish: 'மெது வடை' }] }
    expect(decodePlan(encodePlan(p))).toEqual(p)
  })
  it('behind = late start, or past the planned end; replan shifts the rest', () => {
    const s: Session = { ...freshSession(t0 + 3 * MIN), step: 1 }
    expect(timing(plan, ordered, s, t0 + 4 * MIN).behind_s).toBe(180)
    expect(timing(plan, ordered, s, t0 + 15 * MIN).behind_s).toBe(300)
    const r = replan(plan, ordered, s, t0 + 4 * MIN)
    expect(r.serve_at).toBe('2026-12-18T09:03:00.000Z')
    expect(r.sequence[1].planned_start).toBe('2026-12-18T08:13:00.000Z')
    expect(timing(r, orderSteps(feast, r, null), s, t0 + 4 * MIN).behind_s).toBe(0)
  })
  it('CookState carries dish, timing and timers', () => {
    const s = cookReducer({ ...freshSession(t0), step: 1 }, { type: 'timer', op: 'start', name: 'soak', minutes: 5 }, ordered, t0)
    const st = cookState('demo-feast', 'en', s, ordered, plan, t0 + 60_000, (x) => x.text_en, 'gather')
    expect(st).toMatchObject({ step_index: 1, dish: 'Medu vadai', on_step_s: 60, behind_s: 0, serve_at: plan.serve_at })
    expect(st.timers[0]).toMatchObject({ name: 'soak', total_s: 300, remaining_s: 240, running: true, done: false })
    expect(cookState('x', 'en', freshSession(t0), ordered, null, t0, (x) => x.text_en, 'gather'))
      .toMatchObject({ step_text: 'gather', expected_step_s: null, projected_finish: null, behind_s: 0 })
  })
})
