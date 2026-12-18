// TS port of backend/andaaz/together.py for demo mode (greedy backward list scheduling). Keep the two in step.
import type { CrewMember, Step, TogetherItem, TogetherPlan } from '../types'

const PASSIVE_MIN = 8
const PASSIVE_WORDS = /pressure[- ]?cook|whistle|soak|simmer|ferment|marinat|\brest\b|set aside|steam|let (it |them |the \w+ )?(cool|rest|stand|sit|drop|settle)/i
const BALANCE_SLACK_MIN = 15
const MIN = 60000

export function stepMinutes(s: Step): number {
  if (s.duration_min) return s.duration_min
  const whistles = s.cues.filter((c) => c.kind === 'whistle').reduce((n, c) => n + (c.count ?? 0), 0)
  return whistles ? whistles * 3 + 10 : 5
}

export const isPassive = (s: Step) =>
  stepMinutes(s) >= PASSIVE_MIN && (s.cues.some((c) => c.kind === 'whistle') || PASSIVE_WORDS.test(s.text_en))

function latestEnd(busy: [number, number][], minutes: number, deadline: number) {
  let end = deadline
  for (const [start, stop] of [...busy].sort((a, b) => b[0] - a[0])) if (start < end && end - minutes * MIN < stop) end = start
  return end
}

export function schedule(dishes: { id: string; title: string; steps: Step[] }[], serveAt: Date,
  crew: CrewMember[]): Omit<TogetherPlan, 'notices'> {
  const busy = new Map(crew.map((h) => [h.name, [] as [number, number][]]))
  const load = new Map(crew.map((h) => [h.name, 0]))
  const todo = dishes.filter((d) => d.steps.length).map((d) => ({ dish: d, k: d.steps.length - 1, deadline: serveAt.getTime(),
    helper: null as string | null, left: d.steps.reduce((n, s) => n + stepMinutes(s), 0), ready: 0 }))
  const placed: (Omit<TogetherItem, 'start_at' | 'end_at'> & { start: number; end: number })[] = []
  for (let open = todo.filter((t) => t.k >= 0); open.length; open = todo.filter((t) => t.k >= 0)) {
    const t = open.reduce((a, b) => (b.deadline > a.deadline || (b.deadline === a.deadline && b.left > a.left) ? b : a))
    const step = t.dish.steps[t.k]
    const minutes = stepMinutes(step), passive = isPassive(step)
    const able = crew.filter((h) => !(h.beginner && step.safety.length)).map((h) => h.name)
    if (!able.length) throw new Error(`"${step.text_en}" has a safety warning; add a helper who is not a beginner`)
    const leastOf = (names: string[]) => names.reduce((a, b) => (load.get(b)! < load.get(a)! ? b : a))
    let end: number, helper: string
    if (passive) {
      end = t.deadline
      helper = t.helper && able.includes(t.helper) ? t.helper : leastOf(able)
    } else {
      const ends = new Map(able.map((h) => [h, latestEnd(busy.get(h)!, minutes, t.deadline)]))
      end = Math.max(...ends.values())
      const tied = able.filter((h) => ends.get(h) === end)
      const least = Math.min(...tied.map((h) => load.get(h)!))
      helper = t.helper && tied.includes(t.helper) && load.get(t.helper)! - least <= BALANCE_SLACK_MIN ? t.helper : leastOf(tied)
      busy.get(helper)!.push([end - minutes * MIN, end])
      load.set(helper, load.get(helper)! + minutes)
    }
    const start = end - minutes * MIN
    if (t.k === t.dish.steps.length - 1) t.ready = end
    placed.push({ step_id: step.id, dish_id: t.dish.id, dish: t.dish.title, label: step.text_en, helper, start, end, minutes, passive })
    Object.assign(t, { k: t.k - 1, deadline: start, helper, left: t.left - minutes })
  }
  placed.sort((a, b) => a.start - b.start || a.end - b.end)
  const iso = (n: number) => new Date(n).toISOString()
  const timeline: TogetherItem[] = placed.map(({ start, end, ...p }) => ({ ...p, start_at: iso(start), end_at: iso(end) }))
  return {
    timeline,
    perHelper: Object.fromEntries(crew.map((h) => [h.name, timeline.filter((p) => p.helper === h.name)])),
    dishes: todo.map((t) => ({ id: t.dish.id, title: t.dish.title, ready_at: iso(t.ready) })),
    start_at: timeline[0]?.start_at ?? serveAt.toISOString(),
  }
}
