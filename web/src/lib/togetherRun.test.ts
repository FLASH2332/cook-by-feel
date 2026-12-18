import { describe, expect, it } from 'vitest'
import { step as full } from '../demo/pongal'
import type { Step } from '../types'
import { decodePlan, encodePlan, toCookPlan, type TogetherCookPlan as CookPlan } from './planParam'
import { schedule } from './together'
import { cookProgress, replan, type Progress } from './togetherRun'
import { orderSteps } from './cookState'

const MIN = 60000
const step = (s: Partial<Step> & Pick<Step, 'id' | 'text_en'>) => full({ start_s: 0, end_s: 1, ...s })
const SERVE = new Date('2027-01-15T07:00:00Z') // 12:30 IST
const whistle = (n: number) => [{ kind: 'whistle' as const, text_en: `${n} whistles`, text_hi: '', text_ta: '', count: n }]
const dal = { id: 'r1:dal', title: 'Dal', steps: [
  step({ id: 'd1', text_en: 'Pressure cook the dal.', cues: whistle(3) }),
  step({ id: 'd2', text_en: 'Temper with mustard.', duration_min: 5 })] }
const rice = { id: 'r2:rice', title: 'Rice', steps: [
  step({ id: 'r1', text_en: 'Pressure cook the rice.', cues: whistle(2) }),
  step({ id: 'r2', text_en: 'Fluff the rice and add cashews.', duration_min: 5 })] }
const together = schedule([dal, rice], SERVE, [{ name: 'Meena' }, { name: 'Ravi' }])
const plan: CookPlan = toCookPlan(together)
const T0 = new Date(together.start_at).getTime() // 11:50 IST: rice goes on the (only) cooker
const at = (min: number) => new Date(T0 + min * MIN)
const iso = (min: number) => at(min).toISOString()
const none: Progress = { done: {}, started: {} }
const clock = (ms: number) => `+${(ms - T0) / MIN}`
const item = (r: ReturnType<typeof replan>, id: string) => r.items.find((s) => s.id === id)!
const ids = (dish: string) => plan.sequence.filter((s) => s.dish_id === dish).map((s) => s.id)

describe('the plan handed to the cook-along', () => {
  it('keeps the merged sequence of several recipes', () => {
    expect(plan.sequence.map((s) => s.label)).toEqual([
      'Rice: put it on the cooker', 'Rice: pressure-cook (passive, 2 whistles ≈ 4 min), then turn off the heat',
      'Rice: let the pressure drop (passive, 10 min)', 'Dal: put it on the cooker',
      'Dal: pressure-cook (passive, 3 whistles ≈ 7 min), then turn off the heat', 'Dal: let the pressure drop (passive, 10 min)',
      'Dal: temper with mustard', 'Rice: fluff the rice and add cashews'])
    expect(new Set(plan.sequence.map((s) => s.recipe_id))).toEqual(new Set(['r1', 'r2']))
    expect(plan.sequence[1].timer).toEqual({ name: 'Rice: whistles', minutes: 4 })
  })

  it('round-trips through a URL-safe parameter, Tamil and Hindi included', () => {
    const p = { ...plan, sequence: plan.sequence.map((s) => ({ ...s, dish: 'வெண் பொங்கல் / खिचड़ी' })) }
    const param = encodePlan(p)
    expect(param).toMatch(/^[A-Za-z0-9_-]+$/)
    expect(decodePlan(param)).toEqual(p)
    expect(decodePlan(encodePlan(plan))).toEqual(plan)
  })
})

describe('replan while cooking together', () => {
  it('on time: the plan stands', () => {
    const r = replan(plan, none, at(0), clock)
    expect(r.items.map((s) => s.start)).toEqual(plan.sequence.map((s) => new Date(s.planned_start).getTime()))
    expect(r.late_min).toBe(0)
    expect(r.drift).toEqual([])
    expect(r.now.map((s) => s.label)).toEqual(['Rice: put it on the cooker'])
  })

  it('a late start shifts the rest, the single cooker included, and projects lateness per dish', () => {
    const r = replan(plan, none, at(10), clock)
    expect(r.drift.map((d) => [d.id, d.over_min])).toEqual([[ids('r2:rice')[0], 10]])
    // rice cooker 10 min late → the dal can't go on the cooker until the rice's pressure has dropped
    const riceOff = item(r, ids('r2:rice')[2]).end, dalOn = item(r, ids('r1:dal')[0]).start
    expect(dalOn).toBe(riceOff)
    expect(r.dishes.map((d) => [d.dish, d.late_min])).toEqual([['Rice', 0], ['Dal', 10]])
    expect(r.late_min).toBe(10)
    expect(r.suggestions).toContain("You're 10 min behind serving time.")
    expect(r.suggestions.some((s) => s.startsWith('To catch up, skip or simplify: "Rice: fluff the rice and add cashews"'))).toBe(true)
  })

  it('a running timer is kept where it is; hands are told what to do meanwhile', () => {
    const [on, whistles, drop] = ids('r2:rice')
    const r = replan(plan, { done: { [on]: iso(3) }, started: {} }, at(5), clock)
    expect(item(r, whistles)).toMatchObject({ start: at(3).getTime(), status: 'running', left_min: 2 })
    expect(item(r, drop).start).toBe(at(7).getTime())
    expect(r.cooking.map((s) => s.id)).toEqual([whistles])
    expect(r.late_min).toBe(1)    // rice put on 1 min late → the cooker is free for the dal 1 min late
    expect(r.dishes.map((d) => [d.dish, d.late_min])).toEqual([['Rice', 0], ['Dal', 1]])
    expect(r.suggestions[0]).toBe('Hands free until +17: Rice has 2 min to go. Next: Dal: put it on the cooker.')
  })

  it('an overrunning hands-on step is drift and pushes its dish', () => {
    const r = replan(plan, { done: {}, started: { [ids('r2:rice')[0]]: iso(0) } }, at(9), clock)
    expect(r.drift[0]).toMatchObject({ id: ids('r2:rice')[0], over_min: 7 })
    expect(item(r, ids('r2:rice')[0])).toMatchObject({ status: 'running', end: at(11).getTime() })
    expect(r.late_min).toBe(9)
  })

  it('while the dal cooks, the other dish is suggested; a free helper is asked when late', () => {
    const rice = ids('r2:rice'), dalIds = ids('r1:dal')
    const done = Object.fromEntries([...rice.slice(0, 3), dalIds[0]].map((id, n) => [id, iso([2, 6, 16, 30][n])]))
    const r = replan(plan, { done, started: {} }, at(35), clock)
    expect(r.cooking.map((s) => s.id)).toEqual([dalIds[1]])
    expect(r.now.map((s) => s.label)).toEqual(['Rice: fluff the rice and add cashews'])
    expect(r.suggestions[0]).toBe('Do "Rice: fluff the rice and add cashews" now while Dal cooks (2 min left).')
    expect(r.dishes.map((d) => [d.dish, d.late_min])).toEqual([['Rice', 0], ['Dal', 12]])
    expect(r.suggestions).toContain('Serve Rice first (ready by +40); Dal follows at +52.')

    const late = replan(plan, { done: {}, started: {} }, at(30), clock)
    expect(late.suggestions.some((s) => /^Ask (Meena|Ravi) to /.test(s))).toBe(true)
  })

  it('a prep-ahead item holds its step back by its lead time once it is started', () => {
    const withPrep = toCookPlan(schedule([{ ...dal, prep_ahead: [{ id: 'p1', text_en: 'Soak the dal.', lead_min: 30, step_id: 'd1' }] }],
      SERVE, [{ name: 'Meena' }]))
    const prep = withPrep.sequence[0]
    expect(prep.kind).toBe('prep')
    const start = new Date(prep.planned_start).getTime()
    const r = replan(withPrep, { done: {}, started: { [prep.id]: new Date(start + 20 * MIN).toISOString() } }, new Date(start + 21 * MIN), clock)
    const first = r.items.find((s) => s.kind === 'start')!
    expect(first.start).toBe(start + 50 * MIN)
  })
})

describe('inside the cook-along', () => {
  it("Cook lists this recipe's steps once each; the passive parts run on from when the cook moved on", () => {
    const r1 = { id: 'r1', steps: dal.steps } as unknown as Parameters<typeof orderSteps>[0]
    expect(orderSteps(r1, plan, null).map((x) => [x.step.id, x.plan?.kind])).toEqual([['d1', 'start'], ['d2', 'step']])
    // dal put on the cooker 3 min late; the cook moved on to "temper" 3 min after that
    const [on, whistles] = ids('r1:dal')
    const dalOn = new Date(plan.sequence.find((s) => s.id === on)!.planned_start).getTime()
    const p = cookProgress(plan, 'r1', ['d1'], 'd2', dalOn + 5 * MIN, new Date(dalOn + 6 * MIN))
    expect(p.done).toMatchObject({ [on]: new Date(dalOn + 5 * MIN).toISOString(), ...Object.fromEntries(ids('r2:rice').slice(0, 3).map((id) => [id, expect.any(String)])) })
    expect(p.started[ids('r1:dal')[3]]).toBe(new Date(dalOn + 5 * MIN).toISOString())
    const r = replan(plan, p, new Date(dalOn + 6 * MIN), clock)
    expect(item(r, whistles)).toMatchObject({ status: 'running', start: dalOn + 5 * MIN })
    expect(r.dishes.find((d) => d.dish === 'Dal')!.late_min).toBe(3)
  })
})

describe('a soak put on the evening before', () => {
  it('is taken as done on plan when the cook-along is opened in the morning', () => {
    const urad = { id: 'r1:vadai', title: 'Vadai', steps: [step({ id: 'm1', text_en: 'Soak the urad dal.', duration_min: 600 }),
      step({ id: 'm2', text_en: 'Grind the batter.', duration_min: 15 })] }
    const p = toCookPlan(schedule([urad], SERVE, [{ name: 'Meena' }]))
    const grind = p.sequence.find((s) => s.step_id === 'm2')!
    const at6 = new Date(grind.planned_start).getTime()
    const r = replan(p, cookProgress(p, 'r1', ['m1'], 'm2', at6, new Date(at6)), new Date(at6), clock)
    expect(r.late_min).toBe(0)
    expect(r.now.map((s) => s.label)).toEqual(['Vadai: grind the batter'])
  })
})
