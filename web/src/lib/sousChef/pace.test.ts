import { describe, expect, it } from 'vitest'
import { conflict, facts, guard, passive } from './pace'
import { NOW, STEPS, done, state, timer } from './fixtures'

const at = (min: number) => new Date(Date.parse(NOW) + min * 60_000).toISOString()

describe('facts', () => {
  it('overrun needs half again and two minutes', () => {
    expect(facts(state({ on_step_s: 420 }), STEPS).overrun).toBe(false)
    expect(facts(state({ on_step_s: 450 }), STEPS).overrun).toBe(true)
    expect(facts(state({ on_step_s: 150, expected_step_s: 60 }), STEPS).overrun).toBe(false)
  })
  it('timers soon, done and unattended', () => {
    const f = facts(state({ timers: [done('dal', 's1'), timer('rice', 's2', 45), done('jaggery', 's2')] }), STEPS)
    expect(f.timers_soon).toEqual(['rice'])
    expect(f.timers_done).toEqual(['dal', 'jaggery'])
    expect(f.unattended).toEqual(['dal'])
  })
  it('projects the finish and lateness', () => {
    const f = facts(state({ serve_at: at(5) }), STEPS)
    expect(f.projected_finish).toBe(Date.parse(at(8)))
    expect(f.late_by_s).toBe(180)
    expect(facts(state({ timers: [timer('dal', 's1', 900)] }), STEPS).projected_finish).toBe(Date.parse(at(15)))
    expect(facts(state({ projected_finish: at(60) }), STEPS).projected_finish).toBe(Date.parse(at(60)))
  })
  it('knows passive steps', () => {
    expect(passive(STEPS[0])).toBe(true)
    expect(passive(STEPS[1])).toBe(false)
    expect(passive({ id: 'x', text_en: 'Soak the dal for an hour.', duration_min: null, cues: [] })).toBe(true)
  })
})

describe('conflict', () => {
  it('holds pausing a cooking timer, not a named kitchen timer', () => {
    const s = state({ step_index: 1, step_id: 's1', timers: [timer('dal', 's1', 400), timer('tea', null, 200)] })
    const v = conflict({ type: 'timer', op: 'pause' }, s, STEPS, 'en')
    expect(v?.[0]).toBe('hold')
    expect(v?.[1]).toContain("won't stop the food cooking")
    expect(conflict({ type: 'timer', op: 'pause', name: 'tea' }, s, STEPS, 'en')).toBeNull()
    expect(conflict({ type: 'timer', op: 'cancel', name: 'Dal' }, s, STEPS, 'hi')?.[0]).toBe('hold')
  })
  it('leaving a step with a running timer', () => {
    const passiveStep = state({ step_index: 1, step_id: 's1', timers: [timer('dal', 's1', 400)] })
    expect(conflict({ type: 'goto_step', to: 'next' }, passiveStep, STEPS, 'en')?.[0]).toBe('info')
    const active = state({ timers: [timer('jaggery', 's2', 200)] })
    expect(conflict({ type: 'goto_step', to: 'next' }, active, STEPS, 'en')?.[0]).toBe('hold')
    expect(conflict({ type: 'goto_step', to: 'back' }, active, STEPS, 'en')).toBeNull()
    expect(conflict({ type: 'goto_step', to: 'next' }, state({ timers: [timer('jaggery', 's2', 30)] }), STEPS, 'en')).toBeNull()
  })
  it('holds skipping steps', () => {
    expect(conflict({ type: 'goto_step', to: 4 }, state({ step_index: 1, step_id: 's1' }), STEPS, 'en'))
      .toEqual(['hold', 'That skips steps 2 to 3. Say yes to skip them.'])
  })
  it('holds timers past serve time or far longer than Paati', () => {
    const s = state({ serve_at: at(10), timers: [timer('jaggery', 's2', 300)] })
    const v = conflict({ type: 'timer', op: 'add_time', minutes: 10 }, s, STEPS, 'en')
    expect(v?.[0]).toBe('hold')
    expect(v?.[1]).toContain('5 min past your serve time')
    expect(conflict({ type: 'timer', op: 'start', minutes: 8 }, s, STEPS, 'en')).toBeNull()
    expect(conflict({ type: 'timer', op: 'start', minutes: 15 }, state(), STEPS, 'en')?.[0]).toBe('hold')
    expect(conflict({ type: 'timer', op: 'start', minutes: 15, name: 'rice' }, state(), STEPS, 'en')).toBeNull()
  })
})

it('guard holds and runs, without repeating a finished timer on every command', () => {
  const s = state({ timers: [done('dal', 's1'), timer('jaggery', 's2', 200)] })
  const [run, held] = guard([{ type: 'show', panel: 'ingredients' }, { type: 'goto_step', to: 'next' }], s, STEPS, 'ta')
  expect(held).toEqual([{ type: 'goto_step', to: 'next' }])
  expect(run.map((a) => a.type)).toEqual(['alert', 'show'])
  expect(run[0]).toMatchObject({ level: 'warn' })
})

it('a kitchen timer started on the ingredients list does not hold next', () => {
  expect(conflict({ type: 'goto_step', to: 'next' }, state({ step_index: 0, step_id: null, timers: [timer('rice', null, 280)] }), STEPS, 'en')).toBeNull()
})
