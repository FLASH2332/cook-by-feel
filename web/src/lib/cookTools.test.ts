import { afterEach, describe, expect, it } from 'vitest'
import type { CookAction, CookState } from './cookActions'
import type { CookControllerApi } from './cookController'
import { actionToCall, cookTools, guardCall } from './cookTools'
import { demoAssist } from './sousChef/demo'
import { matchFast } from './sousChef/fastPath'
import { FULL_STEPS, STEPS, state, timer } from './sousChef/fixtures'
import { callTool, listTools, registerTools } from './uiTools'

const off: (() => void)[] = []
afterEach(() => { off.splice(0).forEach((f) => f()) })

function ui(s: Partial<CookState> = {}) {
  let current = state(s)
  const ran: CookAction[] = []
  const c = { state: () => current, steps: () => FULL_STEPS, plan: () => null, setPlan() {}, playVideo: () => 'playing',
    pictures: async () => 'shown', swaps: () => 'swaps', ask: async () => 'answer', rescue: async (p: string) => `fixes for ${p}`,
    run: (a: CookAction) => {
      ran.push(a)
      if (a.type === 'timer' && a.op === 'start') current = { ...current, timers: [...current.timers, timer(a.name ?? 'Step 2', 's2', (a.minutes ?? 5) * 60)] }
    } } as CookControllerApi
  off.push(registerTools(cookTools(c)))
  return { ran }
}

it('generates the cook tools from one table', () => {
  ui()
  const names = listTools().map((t) => t.name)
  expect(names).toEqual(expect.arrayContaining(['get_state', 'next_step', 'goto_step', 'show_panel', 'video', 'video_seek',
    'timer_start', 'timer_pause', 'timer_resume', 'timer_reset', 'timer_cancel', 'timer_add_time', 'timers_list',
    'set_language', 'add_note', 'replan', 'show_pictures', 'ask_recipe', 'rescue']))
  expect(listTools().every((t) => t.description && t.inputSchema.type === 'object')).toBe(true)
})

it('every fast-path command becomes a tool call that runs the same action', async () => {
  const phrases = ['next', 'go back', 'go to step 3', 'back to the ingredients', 'read it again', 'be quiet', 'show the ingredients',
    'close the panel', 'pause the video', 'start a 5 minute timer for rice', 'add 2 minutes to the rice timer',
    'cancel the tea timer', 'switch to hindi', 'replan']
  for (const p of phrases) {
    const { ran } = ui()
    const [action] = matchFast(p)!
    const { name, args } = actionToCall(action)
    expect((await callTool(name, args, { guard: false })).ok, p).toBe(true)
    const same = action.type === 'goto_step' && action.to === 'ingredients' ? { ...action, to: 0 } : action // same step
    expect(ran[0], p).toEqual(same)
    off.splice(0).forEach((f) => f())
  }
})

it('tool results say what happened, read from the new state', async () => {
  ui()
  expect((await callTool('timer_start', { name: 'rice', minutes: 5 })).text).toBe('Timer "rice" running, 5:00 left of 10:00.')
  expect((await callTool('timer_pause', { name: 'kettle' })).text).toMatch(/^No such timer\. Timers: "rice" running/)
  expect((await callTool('show_panel', { panel: 'swaps' })).text).toBe('swaps panel open.')
})

describe('the time guard by tool name (twin of backend pace.tool_conflict)', () => {
  const s = state({ step_index: 1, step_id: 's1', timers: [timer('dal', 's1', 400), timer('tea', null, 200)] })
  it.each([
    ['timer_pause', {}, 'hold'], ['timer_pause', { name: 'tea' }, null], ['next_step', {}, 'note'],
    ['goto_step', { step: 4 }, 'hold'], ['show_panel', { panel: 'plan' }, null],
  ])('%s %j', (name, args, want) => {
    const v = guardCall(name, args, s, STEPS)
    expect(v ? Object.keys(v)[0] : null).toBe(want)
  })
  it('15 min on a 5 min step is held unless it is the 12 min step', () => {
    expect(guardCall('timer_start', { minutes: 15 }, state(), STEPS)).toHaveProperty('hold')
    expect(guardCall('timer_start', { minutes: 15, step: 1 }, state(), STEPS)).toBeNull()
  })
})

it('demo mode answers in the backend\'s shape and holds what time forbids', () => {
  const req = { messages: [{ role: 'user' as const, content: [{ text: "I'm done with the jaggery" }] }], tools: [], lang: 'en' as const,
    state: state({ timers: [timer('jaggery', 's2', 200)] }), dish: null, order: [], said: [], localNow: '' }
  const r = demoAssist(req, STEPS)
  expect(r.held.map((h) => h.name)).toEqual(['next_step'])
  expect(r.calls.map((c) => c.name)).toEqual(['timer_start'])
  expect(r.message.content.filter((b) => 'toolUse' in b)).toHaveLength(2)
})

it('the rescue tool passes what went wrong and returns the options text', async () => {
  ui()
  expect((await callTool('rescue', { problem: 'too salty' })).text).toBe('fixes for too salty')
})
