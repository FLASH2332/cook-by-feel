// The UI as tools: each screen registers what it can do, in MCP's tool shape ({name, description, inputSchema}),
// and the sous-chef's agent loop sends listTools() to the model and runs its calls with callTool(). Nothing about
// the UI is hardcoded in the agent. Where the browser offers WebMCP (document.modelContext / the older
// navigator.modelContext, Chrome origin trial), the same tools are registered there too, so a browser agent can
// drive the app the same way. Arguments are checked against the schema before a tool runs (model proposes, code
// disposes); a tool's guard can hold a call until the cook says yes.

export interface Prop {
  type: 'string' | 'number' | 'integer' | 'boolean'
  description?: string
  enum?: string[]
  minimum?: number
  maximum?: number
}
export interface InputSchema { type: 'object'; properties: Record<string, Prop>; required?: string[] }
export type Args = Record<string, unknown>
/** hold: don't run until the cook confirms; note: run, and say this too. */
export type Verdict = { hold: string } | { note: string } | null

export interface UiTool {
  name: string
  description: string
  inputSchema: InputSchema
  execute(args: Args): string | Promise<string>   // what happened, for the model to observe
  guard?(args: Args): Verdict
}
export interface ToolResult { ok: boolean; text: string; held?: string; note?: string }

const tools = new Map<string, UiTool>()

interface ModelContext {
  registerTool(t: { name: string; description: string; inputSchema: InputSchema; execute(a: Args): Promise<unknown> },
    o?: { signal: AbortSignal }): void
  unregisterTool?(name: string): void
}
const modelContext = (): ModelContext | undefined =>
  (globalThis.document as unknown as { modelContext?: ModelContext } | undefined)?.modelContext
  ?? (globalThis.navigator as unknown as { modelContext?: ModelContext } | undefined)?.modelContext

/** Register a tool; returns the function that unregisters it. A later registration of the same name wins. */
export function registerTool(t: UiTool): () => void {
  tools.set(t.name, t)
  const mc = modelContext(), stop = new AbortController()
  try { // experimental API whose shape still changes between Chrome versions: never let it break the app
    mc?.registerTool({ name: t.name, description: t.description, inputSchema: t.inputSchema,
      execute: async (args) => ({ content: [{ type: 'text', text: (await callTool(t.name, args)).text }] }) }, { signal: stop.signal })
  } catch { /* WebMCP unavailable or refused: the in-app registry still works */ }
  return () => {
    if (tools.get(t.name) === t) tools.delete(t.name)
    stop.abort()
    try { mc?.unregisterTool?.(t.name) } catch { /* already gone */ }
  }
}

export function registerTools(list: UiTool[]): () => void {
  const off = list.map(registerTool)
  return () => off.forEach((f) => f())
}

export const listTools = () => [...tools.values()].map(({ name, description, inputSchema }) => ({ name, description, inputSchema }))

/** Why `args` don't fit the schema, or null. Unknown arguments are dropped, not refused. */
export function checkArgs(schema: InputSchema, args: Args): string | null {
  for (const k of schema.required ?? []) if (args[k] === undefined || args[k] === null) return `Missing argument "${k}".`
  for (const [k, v] of Object.entries(args)) {
    const p = schema.properties[k]
    if (!p || v === undefined || v === null) continue
    const ok = p.type === 'integer' ? Number.isInteger(v) : p.type === 'number' ? typeof v === 'number' && Number.isFinite(v) : typeof v === p.type
    if (!ok) return `"${k}" must be a ${p.type}.`
    if (p.enum && !p.enum.includes(v as string)) return `"${k}" must be one of ${p.enum.join(', ')}.`
    if ((p.minimum !== undefined && (v as number) < p.minimum) || (p.maximum !== undefined && (v as number) > p.maximum))
      return `"${k}" must be between ${p.minimum ?? '-∞'} and ${p.maximum ?? '∞'}.`
  }
  return null
}

/** Run a tool by name. `guard: false` for calls the backend's time policy already passed. */
export async function callTool(name: string, args: Args = {}, { guard = true } = {}): Promise<ToolResult> {
  const t = tools.get(name)
  if (!t) return { ok: false, text: `No tool named ${name} here. Available: ${[...tools.keys()].join(', ')}.` }
  const clean = Object.fromEntries(Object.entries(args).filter(([k, v]) => k in t.inputSchema.properties && v !== null))
  const bad = checkArgs(t.inputSchema, clean)
  if (bad) return { ok: false, text: bad }
  const v = guard ? t.guard?.(clean) ?? null : null
  if (v && 'hold' in v) return { ok: false, text: `Held, not done: ${v.hold}`, held: v.hold }
  try {
    return { ok: true, text: await t.execute(clean), ...(v ? { note: v.note } : {}) }
  } catch (e) {
    return { ok: false, text: (e as Error).message }
  }
}
