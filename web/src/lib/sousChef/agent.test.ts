import { describe, expect, it, vi } from 'vitest'
import type { CookAction, CookState } from '../cookActions'
import { GAP_MS, SousChef, localIso } from './agent'
import { STEPS, done, state, timer } from './fixtures'
import type { SousReply } from './types'

function setup(s: Partial<CookState> = {}, reply: Partial<SousReply> = {}) {
  let current = state(s), clock = 0
  const ran: CookAction[] = []
  const assist = vi.fn(async () => ({ say: null, actions: [], held: [], deadline_at: null, ...reply }))
  const agent = new SousChef({
    controller: () => ({ state: () => current, run: (a) => { ran.push(a) } }),
    steps: () => STEPS, assist, now: () => clock,
  })
  return { agent, ran, assist, set: (o: Partial<CookState>) => { current = { ...current, ...o } }, advance: (ms: number) => { clock += ms } }
}

describe('hearing the cook', () => {
  it('runs obvious commands at once, without the model', async () => {
    const { agent, ran, assist } = setup()
    await agent.hear('show the ingredients')
    await agent.hear('start a 5 minute timer for rice')
    expect(ran).toEqual([{ type: 'show', panel: 'ingredients' }, { type: 'timer', op: 'start', minutes: 5, name: 'rice' }])
    expect(assist).not.toHaveBeenCalled()
  })

  it('holds a command time forbids, then runs it on yes', async () => {
    const { agent, ran } = setup({ timers: [timer('jaggery', 's2', 200)] })
    await agent.hear('next')
    expect(ran).toEqual([{ type: 'alert', level: 'warn', text: expect.stringContaining('this step needs you') }])
    expect(agent.held?.actions).toEqual([{ type: 'goto_step', to: 'next' }])
    await agent.hear('haan')
    expect(ran.at(-1)).toEqual({ type: 'goto_step', to: 'next' })
    expect(agent.held).toBeNull()
  })

  it('drops a held command on no, and forgets it after a while', async () => {
    const { agent, ran, advance } = setup({ step_index: 1, step_id: 's1', timers: [timer('dal', 's1', 400)] })
    await agent.hear('pause the timer')
    await agent.hear('no')
    expect(ran.at(-1)).toEqual({ type: 'say', text: "OK, I'll leave it." })
    await agent.hear('pause the timer')
    advance(120_000)
    await agent.hear('yes')
    expect(ran.filter((a) => a.type === 'timer')).toEqual([])
  })

  it('sends only addressed talk to the model, with the state and a deadline as serve time', async () => {
    const { agent, ran, assist } = setup({}, { say: 'Noted.', actions: [{ type: 'replan', reason: 'deadline' }],
      held: [{ type: 'goto_step', to: 4 }], deadline_at: '2026-12-18T13:30:00.000Z' })
    await agent.hear('ha ha that is funny')
    expect(assist).not.toHaveBeenCalled()
    expect(agent.log.at(-1)).toMatchObject({ who: 'you', ignored: true })
    await agent.hear('guests at 7, chef')
    expect(assist).toHaveBeenCalledWith(expect.objectContaining({ utterance: 'guests at 7, chef', lang: 'en', history: [] }))
    expect(ran).toEqual([{ type: 'say', text: 'Noted.' }, { type: 'replan', reason: 'deadline' }])
    expect(agent.held?.actions).toEqual([{ type: 'goto_step', to: 4 }])
    expect(agent.state().serve_at).toBe('2026-12-18T13:30:00.000Z')
    await agent.hear('the rice looks dry', true)       // push-to-talk counts as addressed
    expect(assist).toHaveBeenLastCalledWith(expect.objectContaining({ history: [{ cook: 'guests at 7, chef', chef: 'Noted.' }] }))
  })

  it('says so when the model cannot be reached', async () => {
    const { agent, ran, assist } = setup()
    assist.mockRejectedValueOnce(new Error('down'))
    await agent.hear('kitna namak?')
    expect(ran).toEqual([{ type: 'alert', level: 'info', text: expect.stringContaining("couldn't reach") }])
    expect(agent.busy).toBe(false)
  })
})

describe('speaking up on its own', () => {
  it('warns once when a timer is about to end', () => {
    const { agent, ran, advance } = setup({ timers: [timer('rice', 's2', 50)] })
    for (let n = 0; n < 120; n++) { agent.tick(); advance(1000) }
    expect(ran).toEqual([{ type: 'alert', level: 'warn', text: 'rice timer: one minute left.' }])
  })

  it('repeats an unattended timer every 2 minutes, 3 times at most, ignoring the gap', () => {
    const { agent, ran, advance } = setup({ timers: [done('dal', 's1'), timer('rice', 's2', 50)] })
    for (let n = 0; n < 600; n++) { agent.tick(); advance(1000) }
    const urgent = ran.filter((a) => a.type === 'alert' && a.level === 'urgent')
    expect(urgent).toHaveLength(3)
    expect(ran.filter((a) => a.type === 'alert' && a.level === 'warn')).toHaveLength(1)
  })

  it('keeps non-urgent alerts apart and checks in once on a long step with Paati\'s cue', () => {
    const { agent, ran, advance, set } = setup({ timers: [timer('rice', 's2', 50)], on_step_s: 460 })
    agent.tick()
    expect(ran).toHaveLength(1)
    advance(GAP_MS - 1000); agent.tick()
    expect(ran).toHaveLength(1)
    advance(1000); agent.tick()
    expect(ran[1]).toEqual({ type: 'say', text: 'Take your time. Paati waits till: Thick and glossy. Say next when it looks like that.' })
    set({ on_step_s: 2000 }); advance(GAP_MS * 10); agent.tick()
    expect(ran).toHaveLength(2)
    expect(ran.some((a) => a.type === 'goto_step')).toBe(false)   // never moves the cook on
  })

  it('counts down the last 10 minutes and suggests a replan when the serve time slips', () => {
    const now = Date.parse('2026-12-18T12:30:00.000Z')
    const { agent, ran, advance } = setup({ serve_at: new Date(now + 3 * 60_000).toISOString(), on_step_s: 0 })
    for (let n = 0; n < 3; n++) { agent.tick(); advance(GAP_MS) }
    expect(ran).toEqual([{ type: 'alert', level: 'warn', text: '3 min to serve time.' },
      { type: 'alert', level: 'warn', text: "At this pace you'll be about 6 min past serve time. Say replan and I'll rework the rest." }])
  })
})

it('localIso keeps the local offset', () => {
  expect(localIso(0)).toMatch(/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d$/)
})
