import { afterEach, describe, expect, it, vi } from 'vitest'
import type { CookAction, CookState } from '../cookActions'
import type { CookControllerApi } from '../cookController'
import { cookTools } from '../cookTools'
import { registerTools } from '../uiTools'
import { GAP_MS, HOLD_MS, MAX_ROUNDS, SousChef, UNATTENDED_AFTER_MS, brief, localIso, type AgentDeps } from './agent'
import { FULL_STEPS, done, state, timer } from './fixtures'
import type { SousReply, SousRequest } from './types'

const off: (() => void)[] = []
afterEach(() => { off.splice(0).forEach((f) => f()) })

const use = (id: string, name: string, input = {}) => ({ toolUse: { toolUseId: id, name, input } })
/** A backend reply; `message` is built from text + calls unless given. */
function reply(o: Partial<SousReply> = {}): SousReply {
  const calls = o.calls ?? []
  return { text: null, calls, held: [], rejected: [], notes: [], warnings: [],
    message: { role: 'assistant', content: [...(o.text ? [{ text: o.text }] : []), ...calls.map((c) => use(c.id, c.name, c.input))] }, ...o }
}

function setup(s: Partial<CookState> = {}, replies: Partial<SousReply>[] = [], deps: Partial<AgentDeps> = {}) {
  let current = state(s), clock = 0
  const ran: CookAction[] = []
  const ui = { state: () => current, run: (a: CookAction) => { ran.push(a) }, steps: () => FULL_STEPS, plan: () => null,
    setPlan() {}, playVideo: () => 'playing', pictures: async () => 'shown', swaps: () => 'swaps', ask: async (q: string) => `About ${q}: two katori.`, rescue: async () => 'fixes' } as CookControllerApi
  const requests: SousRequest[] = []
  const assist = vi.fn(async (req: SousRequest) => { requests.push(structuredClone(req)); return reply(replies.shift() ?? { text: 'OK.' }) })
  const agent = new SousChef({ controller: () => ui, assist, now: () => clock, ...deps })
  off.push(registerTools(cookTools(ui)), registerTools(agent.tools()))
  return { agent, ran, assist, requests, set: (o: Partial<CookState>) => { current = { ...current, ...o } },
    advance: (ms: number) => { clock += ms } }
}
const STEP = 'Add the jaggery and stir on a low flame until it melts'

describe('listening all the time, in any language', () => {
  it('sends everything the cook says to the model; nothing is "not for me"', async () => {
    const { agent, requests } = setup()
    for (const s of ['इसमें कुछ गड़बड़ लग रही है', 'குழம்பு ரொம்ப தண்ணியா இருக்கு', 'the brown one then']) await agent.hear(s)
    expect(requests).toHaveLength(3)
    expect(requests[0].direct).toBe(false)
    await agent.hear('hmm', true)
    expect(requests[3].direct).toBe(true)
  })

  it('hears the cook over its own voice, stops talking for them, and never answers itself', async () => {
    let talking = true
    const { agent, ran, requests } = setup({}, [], { speaking: () => talking, spoken: () => STEP })
    agent.overhear('add the jaggery and', 'voice')
    await agent.hear(STEP, false, 'voice')
    expect(ran).toEqual([])
    expect(requests).toHaveLength(0)
    agent.overhear('stir on a low my cooker is making noise', 'voice')
    expect(ran).toEqual([{ type: 'stop_speaking' }])
    talking = false
    await agent.hear('my cooker is making noise', false, 'voice')
    await agent.hear('more jaggery', false, 'voice')
    expect(requests).toHaveLength(2)
  })

  it('works the same for Tamil and Hindi: its own words are an echo, new ones are the cook', async () => {
    const ta = 'வெல்லம் சேர்த்து உருகும் வரை கிளறவும்', hi = 'गुड़ डालकर पिघलने तक चलाएँ'
    for (const [said, cook] of [[ta, 'வெல்லம் இல்லை என்ன செய்வது'], [hi, 'गुड़ नहीं है क्या करूँ']]) {
      const { agent, requests } = setup({}, [], { speaking: () => true, spoken: () => said })
      await agent.hear(said, false, 'voice')
      expect(requests, said).toHaveLength(0)
      await agent.hear(cook, false, 'voice')
      expect(requests, cook).toHaveLength(1)
    }
  })

  it('takes a one-word command said over the phone saying that word, and a clip only lets commands or its name through', async () => {
    const { agent, ran, requests } = setup({ step_index: 1, step_id: 's1' }, [], { speaking: () => true, spoken: () => 'Say next when ready' })
    await agent.hear('next', false, 'voice')
    expect(ran).toContainEqual({ type: 'goto_step', to: 'next' })
    await agent.hear('now I put in the rice', false, 'clip')
    expect(requests).toHaveLength(0)
    await agent.hear('chef is this too thick', false, 'clip')
    expect(requests).toHaveLength(1)
  })

  it('answers one at a time when the cook keeps talking, and says only two sentences aloud', async () => {
    const { agent, ran, requests } = setup({}, [{ text: 'One.' }, { text: 'Two. Three! Four.' }])
    await Promise.all([agent.hear('is it thick enough'), agent.hear('and the salt')])
    expect(requests[1].messages.map((m) => m.role)).toEqual(['user', 'assistant', 'user'])
    expect(ran).toEqual([{ type: 'say', text: 'Two. Three!' }])
    expect(agent.busy).toBe(false)
    expect(agent.log.filter((e) => e.who === 'chef').map((e) => e.text)).toEqual(['One.', 'Two. Three! Four.'])
    expect(brief('ஒன்று. இரண்டு. மூன்று.')).toBe('ஒன்று. இரண்டு.')
  })
})
const spoken = (ran: CookAction[]) => ran.filter((a) => a.type === 'say' || (a.type === 'alert' && a.level !== 'info'))

describe('hearing the cook', () => {
  it('runs obvious commands at once through the same UI tools, without the model', async () => {
    const { agent, ran, assist } = setup()
    await agent.hear('show the ingredients')
    await agent.hear('start a 5 minute timer for rice')
    expect(ran).toEqual([{ type: 'show', panel: 'ingredients' }, { type: 'timer', op: 'start', name: 'rice', minutes: 5 }])
    expect(assist).not.toHaveBeenCalled()
  })

  it('holds a command time forbids, then runs it on yes', async () => {
    const { agent, ran } = setup({ timers: [timer('jaggery', 's2', 200)] })
    await agent.hear('next')
    expect(ran).toEqual([{ type: 'alert', level: 'warn', text: expect.stringContaining('this step needs you') }])
    expect(agent.held?.calls).toEqual([{ id: 'next_step', name: 'next_step', input: {} }])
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
    advance(HOLD_MS + 1)
    await agent.hear('yes')
    expect(ran.filter((a) => a.type === 'timer')).toEqual([])
  })

  it('loops: the model calls UI tools, sees their results, then answers', async () => {
    const { agent, ran, requests } = setup({}, [
      { calls: [{ id: 'a', name: 'set_deadline', input: { at: '2026-12-18T13:30:00.000Z' } }, { id: 'b', name: 'replan', input: {} }] },
      { text: 'Noted: ready by 7.' }])
    await agent.hear('guests at 7, chef')
    expect(requests).toHaveLength(2)
    expect(requests[0].tools.map((t) => t.name)).toEqual(expect.arrayContaining(['next_step', 'timer_start', 'show_panel', 'set_deadline', 'ask_recipe']))
    expect(requests[0].tools.find((t) => t.name === 'timer_add_time')!.inputSchema.json.required).toEqual(['minutes'])
    expect(requests[0].order).toEqual(['s1', 's2', 's3', 's4'])
    const [, assistant, results] = requests[1].messages
    expect(assistant.role).toBe('assistant')
    expect(results.content).toEqual([
      { toolResult: { toolUseId: 'a', content: [{ text: 'Deadline set: 2026-12-18T13:30:00.000Z.' }] } },
      { toolResult: { toolUseId: 'b', content: [{ text: 'No plan to rework; noted.' }] } }])
    expect(agent.state().serve_at).toBe('2026-12-18T13:30:00.000Z')
    expect(ran).toEqual([{ type: 'replan', reason: 'cook asked' }, { type: 'say', text: 'Noted: ready by 7.' }])
  })

  it('chains tools and reports failures back to the model', async () => {
    const { agent, ran, requests } = setup({}, [
      { calls: [{ id: 'a', name: 'next_step', input: {} }, { id: 'b', name: 'timer_start', input: { minutes: 'five' } },
        { id: 'c', name: 'fly', input: {} }] }, { text: 'On to the cashews.' }])
    await agent.hear("I'm done with the jaggery", true)
    const results = requests[1].messages[2].content.map((b) => ('toolResult' in b ? b.toolResult : null))
    expect(results[0]).toMatchObject({ content: [{ text: expect.stringContaining('On step') }] })
    expect(results[1]).toMatchObject({ status: 'error', content: [{ text: '"minutes" must be a number.' }] })
    expect(results[2]).toMatchObject({ status: 'error', content: [{ text: expect.stringContaining('No tool named fly') }] })
    expect(ran).toEqual([{ type: 'goto_step', to: 'next' }, { type: 'say', text: 'On to the cashews.' }])
  })

  it('stops after MAX_ROUNDS model steps', async () => {
    const loop = Array.from({ length: 9 }, (_, k) => ({ calls: [{ id: `r${k}`, name: 'timers_list', input: {} }] }))
    const { agent, assist } = setup({}, loop)
    await agent.hear('what timers are running?')
    expect(assist).toHaveBeenCalledTimes(MAX_ROUNDS)
    await agent.hear('and now?')
    // The last loop ended on tool results: the next turn joins them in one user message (providers want turns to alternate).
    const roles = (assist.mock.lastCall![0] as SousRequest).messages.map((m) => m.role)
    expect(roles.every((r, k) => k === 0 || r !== roles[k - 1])).toBe(true)
  })

  it('holds what the backend\'s time policy held, tells the model, and runs it on yes', async () => {
    const { agent, ran, requests } = setup({}, [{ held: [{ id: 'h', name: 'next_step', input: {}, why: 'Stay with the jaggery.' }],
      message: { role: 'assistant', content: [use('h', 'next_step')] } }, { text: 'Sure.' }])
    await agent.hear('move on, chef')
    expect(ran).toEqual([{ type: 'alert', level: 'warn', text: 'Stay with the jaggery.' }])
    expect(agent.held?.calls[0].name).toBe('next_step')
    await agent.hear('yes')
    expect(ran.at(-1)).toEqual({ type: 'goto_step', to: 'next' })
    await agent.hear('thanks chef')
    const last = requests.at(-1)!.messages
    expect(last.some((m) => m.content.some((b) => 'toolResult' in b && b.toolResult.content[0].text.startsWith('Held, not done')))).toBe(true)
    expect(JSON.stringify(last.at(-1))).toContain('The cook said yes to next_step')
  })

  it('tells the model what happened since it last spoke, and what was already said', async () => {
    const { agent, requests } = setup()
    await agent.hear('show the ingredients')
    agent.alert('warn', 'rice timer: one minute left.')
    await agent.hear('how much salt, chef?')
    const first = requests[0].messages[0].content[0] as { text: string }
    expect(first.text).toMatch(/^\(Since you last spoke: The cook said "show the ingredients"; the app did it: ingredients panel open\.\)\nhow much salt/)
    expect(requests[0].said).toEqual([{ text: 'rice timer: one minute left.', ago_s: 0 }])
  })

  it('keeps the last few turns, each starting with the cook', async () => {
    const { agent, requests } = setup()
    for (let k = 0; k < 10; k++) await agent.hear(`question ${k}, chef?`)
    const m = requests.at(-1)!.messages
    expect(m[0]).toMatchObject({ role: 'user', content: [{ text: 'question 3, chef?' }] }) // 6 earlier turns + this one
    expect(m.filter((x) => x.role === 'user')).toHaveLength(7)
  })

  it('says so when the model cannot be reached', async () => {
    const { agent, ran, assist } = setup()
    assist.mockRejectedValueOnce(new Error('down'))
    await agent.hear('kitna namak?')
    expect(ran).toEqual([{ type: 'alert', level: 'info', text: expect.stringContaining("couldn't reach") }])
    expect(agent.busy).toBe(false)
  })
})

describe('not repeating itself', () => {
  it('does not speak or show the same reply twice in a row', async () => {
    const { agent, ran } = setup({}, [{ text: 'Take your time.' }, { text: 'Take your time.' }])
    await agent.hear('wait chef')
    await agent.hear('wait chef')
    expect(spoken(ran)).toEqual([{ type: 'say', text: 'Take your time.' }])
    expect(agent.log.filter((e) => e.who === 'chef')).toHaveLength(1)
  })

  it('does not answer its own voice, or the step being read aloud', async () => {
    const { agent, assist, set, advance } = setup({}, [{ text: 'Keep stirring till the jaggery melts, and the timer is on.' }])
    await agent.hear('what now chef?')
    await agent.hear('stirring till the jaggery melts and the timer is on', false, 'voice')     // the mic heard the phone
    set({ step_index: 3, step_id: 's3', step_text: 'Fry cashews in ghee until golden.', read_aloud: true })
    agent.tick()
    await agent.hear('fry cashews in ghee until golden', false, 'voice')
    expect(assist).toHaveBeenCalledTimes(1)
    advance(60_000)
    await agent.hear('fry cashews in ghee until golden')                        // much later: the cook saying it
    expect(assist).toHaveBeenCalledTimes(2)
  })

  it('a model alert repeating a recent one is not shown again', async () => {
    const { agent, ran, requests } = setup({}, [{ calls: [{ id: 'a', name: 'alert', input: { level: 'warn', text: 'Rice timer: one minute left!' } }] }, {}])
    agent.alert('warn', 'rice timer: one minute left.')
    await agent.hear('anything I should know, chef?')
    expect(ran.filter((a) => a.type === 'alert')).toHaveLength(1)
    expect(JSON.stringify(requests[1].messages)).toContain('Already said recently; not repeated.')
  })

  it('reminds about a finished timer once Cook\'s own "time up" was ignored, then only when the cook moves', async () => {
    // Before: the ticker repeated it every 2 minutes and every command repeated it too.
    const { agent, ran, advance, set } = setup({ timers: [done('dal', 's1')] })
    for (let n = 0; n < 600; n++) { agent.tick(); advance(1000) }
    await agent.hear('show the ingredients')
    await agent.hear('play the video')
    const urgent = () => ran.filter((a) => a.type === 'alert' && a.level === 'urgent')
    expect(urgent()).toEqual([{ type: 'alert', level: 'urgent', text: 'The dal timer has finished. Check it first.' }])
    set({ step_index: 3, step_id: 's3' })                                        // the cook moved on: say it again
    for (let n = 0; n < UNATTENDED_AFTER_MS / 1000 + 30; n++) { agent.tick(); advance(1000) }
    expect(urgent()).toHaveLength(2)
  })

  it('warns once when a timer is about to end, and again only after it is restarted', () => {
    const { agent, ran, advance, set } = setup({ timers: [timer('rice', 's2', 50)] })
    for (let n = 0; n < 120; n++) { agent.tick(); advance(1000) }
    expect(ran).toEqual([{ type: 'alert', level: 'warn', text: 'rice timer: one minute left.' }])
    set({ timers: [timer('rice', 's2', 500)] }); agent.tick()                   // restarted
    advance(6 * 60_000); set({ timers: [timer('rice', 's2', 40)] }); agent.tick()
    expect(ran).toHaveLength(2)
  })

  it('keeps non-urgent alerts apart and checks in once on a long long step with the cue', () => {
    const { agent, ran, advance, set } = setup({ timers: [timer('rice', 's2', 50)], on_step_s: 460 })
    agent.tick()
    expect(ran).toHaveLength(1)
    advance(GAP_MS - 1000); agent.tick()
    expect(ran).toHaveLength(1)
    advance(1000); agent.tick()
    expect(ran[1]).toEqual({ type: 'say', text: 'Wait for: Thick and glossy. Then say next.' })
    set({ on_step_s: 2000 }); advance(GAP_MS * 10); agent.tick()
    expect(ran).toHaveLength(2)
    expect(ran.some((a) => a.type === 'goto_step')).toBe(false)   // never moves the cook on
  })

  it('counts down the last 10 minutes and warns again only when the serve time slips further', () => {
    const now = Date.parse('2026-12-18T12:30:00.000Z')
    const { agent, ran, advance } = setup({ serve_at: new Date(now + 3 * 60_000).toISOString(), on_step_s: 0 })
    for (let n = 0; n < 6; n++) { agent.tick(); advance(GAP_MS) }
    expect(ran).toEqual([{ type: 'alert', level: 'warn', text: '3 min to serve time.' },
      { type: 'alert', level: 'warn', text: "At this pace you'll be about 6 min past serve time. Say replan and I'll rework the rest." }])
  })

  it('suggests preparing the next step once while a step cooks by itself', () => {
    const { agent, ran, advance } = setup({ step_index: 1, step_id: 's1', timers: [timer('dal', 's1', 500)] })
    for (let n = 0; n < 200; n++) { agent.tick(); advance(1000) }
    expect(ran).toEqual([{ type: 'say', text: 'Meanwhile, get ready: Melt the jaggery and stir it in.' }])
  })
})

it('localIso keeps the local offset', () => {
  expect(localIso(0)).toMatch(/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d$/)
})
