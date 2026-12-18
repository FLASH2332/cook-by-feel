import { afterEach, expect, it, vi } from 'vitest'
import { callTool, checkArgs, listTools, registerTool, type UiTool } from './uiTools'

const off: (() => void)[] = []
afterEach(() => { off.splice(0).forEach((f) => f()) })

const timer = (o: Partial<UiTool> = {}): UiTool => ({
  name: 'timer_start', description: 'Start a timer.',
  inputSchema: { type: 'object', properties: { name: { type: 'string' }, minutes: { type: 'number', minimum: 0.25, maximum: 600 } }, required: ['minutes'] },
  execute: (a) => `timer "${a.name ?? 'step'}" started, ${a.minutes}:00 left`, ...o,
})

it('lists registered tools in MCP shape and unregisters them', () => {
  off.push(registerTool(timer()))
  const stop = registerTool({ ...timer(), name: 'video', inputSchema: { type: 'object', properties: {} } })
  expect(listTools().map((t) => t.name)).toEqual(['timer_start', 'video'])
  expect(Object.keys(listTools()[0])).toEqual(['name', 'description', 'inputSchema'])
  stop()
  expect(listTools().map((t) => t.name)).toEqual(['timer_start'])
})

it('runs a call and returns what happened; drops unknown arguments', async () => {
  off.push(registerTool(timer()))
  expect(await callTool('timer_start', { name: 'rice', minutes: 5, colour: 'red' })).toEqual({ ok: true, text: 'timer "rice" started, 5:00 left' })
})

it('checks arguments against the schema before running', async () => {
  const execute = vi.fn(() => 'ran')
  off.push(registerTool(timer({ execute })))
  expect(await callTool('timer_start', {})).toEqual({ ok: false, text: 'Missing argument "minutes".' })
  expect((await callTool('timer_start', { minutes: '5' })).text).toBe('"minutes" must be a number.')
  expect((await callTool('timer_start', { minutes: 900 })).text).toBe('"minutes" must be between 0.25 and 600.')
  expect(checkArgs({ type: 'object', properties: { lang: { type: 'string', enum: ['en', 'hi'] } } }, { lang: 'fr' })).toBe('"lang" must be one of en, hi.')
  expect(checkArgs({ type: 'object', properties: { step: { type: 'integer' } } }, { step: 1.5 })).toBe('"step" must be a integer.')
  expect(execute).not.toHaveBeenCalled()
})

it('a guard holds a call or adds a note; the backend-approved path skips it', async () => {
  off.push(registerTool(timer({ guard: (a) => ((a.minutes as number) > 60 ? { hold: 'Too long.' } : { note: 'Keep an eye on it.' }) })))
  expect(await callTool('timer_start', { minutes: 90 })).toEqual({ ok: false, text: 'Held, not done: Too long.', held: 'Too long.' })
  expect(await callTool('timer_start', { minutes: 5 })).toMatchObject({ ok: true, note: 'Keep an eye on it.' })
  expect(await callTool('timer_start', { minutes: 90 }, { guard: false })).toMatchObject({ ok: true })
})

it('unknown tools and failing tools come back as results, not exceptions', async () => {
  off.push(registerTool(timer({ execute: () => { throw new Error('No step here.') } })))
  expect(await callTool('timer_start', { minutes: 1 })).toEqual({ ok: false, text: 'No step here.' })
  expect((await callTool('fly', {})).text).toMatch(/^No tool named fly here\. Available: timer_start/)
})

it('also registers with WebMCP when the browser has it', async () => {
  const registered: { name: string; execute(a: object): Promise<unknown> }[] = [], gone: string[] = []
  ;(globalThis as { document?: unknown }).document = { modelContext: {
    registerTool: (t: (typeof registered)[number]) => registered.push(t), unregisterTool: (n: string) => gone.push(n) } }
  try {
    const stop = registerTool(timer())
    expect(registered.map((t) => t.name)).toEqual(['timer_start'])
    expect(await registered[0].execute({ minutes: 2 })).toEqual({ content: [{ type: 'text', text: 'timer "step" started, 2:00 left' }] })
    stop()
    expect(gone).toEqual(['timer_start'])
  } finally { delete (globalThis as { document?: unknown }).document }
})
