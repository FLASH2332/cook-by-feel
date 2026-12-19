// TS port of backend/andaaz/together.py for demo mode: greedy backward list scheduling with burners and
// cookers, waiting steps split into parts, prep ahead, warnings. Keep the two in step (together.test.ts
// checks both against web/src/lib/together.fixture.json).
import type { CrewMember, Equipment, Resource, Step, TogetherItem, TogetherPlan, TogetherTimer } from '../types'
import type { PrepAhead } from '../types'

const PASSIVE_MIN = 8
const PASSIVE_WORDS = /pressure[- ]?cook|whistle|soak|simmer|ferment|marinat|\brest\b|set aside|steam|let (it |them |the \w+ )?(cool|rest|stand|sit|drop|settle)/i
const BALANCE_SLACK_MIN = 15
const START_MIN = 2, FINISH_MIN = 3, PREP_MIN = 5, RELEASE_MIN = 10
export const EQUIPMENT: Equipment = { burners: 2, cookers: 1 }
const NIGHT_FROM = 22, NIGHT_TO = 6, EVENING = 21
const KEEP_WARM_MIN = 15
export const IST_MIN = 330 // the backend's default timezone; night hours and warning times use it
const COOKER = /pressure[- ]?cook|whistle/i
const PRESSURE = /pressure/i
const SIMMER = /simmer|steam|boil/i
const SOAK = /soak|ferment|marinat/i
const STOVE = /fry|roast|boil|stir|heat|melt|temper|tadka|saut|cook|simmer|toast|steam/i
const THEN = /,?\s*\bthen\b\s*(.+)$/i
const MIN = 60000

export function stepMinutes(s: Step): number {
  if (s.duration_min) return s.duration_min
  const whistles = s.cues.filter((c) => c.kind === 'whistle').reduce((n, c) => n + (c.count ?? 0), 0)
  return whistles ? whistles * 3 + RELEASE_MIN : 5
}

export const isPassive = (s: Step) =>
  stepMinutes(s) >= PASSIVE_MIN && (s.cues.some((c) => c.kind === 'whistle') || PASSIVE_WORDS.test(s.text_en))

export function fmt(minutes: number) {
  const h = Math.floor(minutes / 60), m = minutes % 60
  return h && m ? `${h} h ${m} min` : h ? `${h} h` : `${m} min`
}
const lower = (t: string) => t.slice(0, 1).toLowerCase() + t.slice(1)
const clean = (t: string) => t.trim().replace(/\.+$/, '')

export interface Part {
  part: 'step' | 'start' | 'wait' | 'finish' | 'prep'; what: string; minutes: number; passive: boolean
  res: Resource[]; timer: string | null; stretch: boolean
}

// What the step does, in back-to-back parts.
export function parts(step: Step): Part[] {
  const m = stepMinutes(step), text = clean(step.text_en)
  if (!isPassive(step)) return [{ part: 'step', what: lower(text), minutes: m, passive: false, res: STOVE.test(text) ? ['burner'] : [], timer: null, stretch: false }]
  const then = THEN.exec(text)
  const head = then ? text.slice(0, then.index) : text
  const wait = m - (then ? FINISH_MIN : 0)
  const whistles = step.cues.filter((c) => c.kind === 'whistle').reduce((n, c) => n + (c.count ?? 0), 0)
  const hands = (what: string, minutes: number, res: Resource[] = []): Part => ({ part: 'start', what, minutes, passive: false, res, timer: null, stretch: false })
  const passive = (what: string, minutes: number, res: Resource[], timer: string, stretch = false, detail?: string): Part =>
    ({ part: 'wait', what: `${what} (passive, ${detail ?? fmt(minutes)})`, minutes, passive: true, res, timer, stretch })
  let out: Part[]
  if (whistles || COOKER.test(head)) {
    const release = whistles && !step.duration_min && !then ? RELEASE_MIN : 0
    const heat = wait - START_MIN - release
    out = [hands('put it on the cooker', START_MIN, ['cooker', 'burner']),
      passive('pressure-cook', heat, ['cooker', 'burner'], 'whistles', false, whistles ? `${whistles} whistles ≈ ${fmt(heat)}` : undefined)]
    if (release) {
      out[1].what += ', then turn off the heat'
      out.push(passive('let the pressure drop', release, ['cooker'], 'pressure drop'))
    }
  } else if (SIMMER.test(head)) {
    const word = SIMMER.exec(head)![0].toLowerCase()
    out = [hands('put it on the stove', START_MIN, ['burner']), passive(word, wait - START_MIN, ['burner'], word)]
  } else if (SOAK.test(head)) {
    let word = SOAK.exec(head)![0].toLowerCase()
    if (word === 'marinat') word = 'marinate'
    out = [hands(`put it to ${word}`, START_MIN), passive(word, wait - START_MIN, [], word, true)]
  } else {
    const p = PRESSURE.test(head)
    out = [passive(lower(head), wait, p ? ['cooker'] : [], p ? 'pressure drop' : 'wait')]
  }
  if (then) out.push({ part: 'finish', what: lower(then[1]), minutes: FINISH_MIN, passive: false, res: [], timer: null, stretch: false })
  return out
}

type Iv = [number, number]
// True if one more interval [start, end) keeps every moment below `cap` concurrent uses.
export function fits(ivs: Iv[], cap: number, start: number, end: number) {
  const points = [start, ...ivs.map(([a]) => a).filter((a) => start < a && a < end)]
  return points.every((p) => ivs.filter(([a, b]) => a <= p && p < b).length < cap)
}

// [part, minutes from its start to the unit's end, minutes from its end to the unit's end]
function spans(ps: Part[]): [Part, number, number][] {
  const out: [Part, number, number][] = []
  let after = 0
  for (const p of [...ps].reverse()) { out.push([p, after + p.minutes, after]); after += p.minutes }
  return out.reverse()
}

// The latest unit end <= deadline at which every part fits its resources and (if given) the helper's hands.
function latest(ps: Part[], deadline: number, used: Record<Resource, Iv[]>, caps: Record<Resource, number>, hands: Iv[] | null) {
  const sp = spans(ps)
  const need = (p: Part): [Iv[], number][] => [...p.res.map((r) => [used[r], caps[r]] as [Iv[], number]), ...(hands && !p.passive ? [[hands, 1] as [Iv[], number]] : [])]
  const cands = new Set([deadline])
  for (const [p, , oe] of sp) for (const [iv] of need(p)) for (const [a] of iv) cands.add(a + oe * MIN)
  for (const end of [...cands].filter((c) => c <= deadline).sort((a, b) => b - a))
    if (sp.every(([p, os, oe]) => need(p).every(([iv, cap]) => fits(iv, cap, end - os * MIN, end - oe * MIN)))) return end
  throw new Error('no time fits') // unreachable: early enough, everything is free
}

const localHour = (t: number, tz: number) => new Date(t + tz * MIN).getUTCHours()
export const night = (t: number, tz = IST_MIN) => { const h = localHour(t, tz); return h >= NIGHT_FROM || h < NIGHT_TO }
// 21:00 local on the evening before the night that t falls in.
function evening(t: number, tz: number) {
  const d = new Date(t + tz * MIN)
  if (d.getUTCHours() < NIGHT_FROM) d.setUTCDate(d.getUTCDate() - 1)
  d.setUTCHours(EVENING, 0, 0, 0)
  return d.getTime() - tz * MIN
}
export const hhmm = (t: number, tz = IST_MIN) => new Date(t + tz * MIN).toISOString().slice(11, 16)

export interface TogetherDish { id: string; title: string; steps: Step[]; prep_ahead?: PrepAhead[] }
type Placed = Omit<TogetherItem, 'start_at' | 'end_at'> & { start: number; end: number }

// One dish still to place, as the dish-choosing rule sees it (backwards: `deadline` is where its next step must end).
export interface Todo { dish: TogetherDish & { index?: number }; k: number; deadline: number; left: number }
// pick: the key of the dish to place next, the largest wins (default: latest deadline, then most work left);
// atNight false: no evening-before soaks and no night warnings (a cook who starts now).
export interface ScheduleOpts { pick?: (t: Todo) => number[]; atNight?: boolean }
const cmpKey = (a: number[], b: number[]) => { for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return a[i] - b[i]; return 0 }

export function schedule(dishes: TogetherDish[], serveAt: Date, crew: CrewMember[], equipment: Partial<Equipment> = {},
  now?: Date, tz = IST_MIN, opts: ScheduleOpts = {}): Omit<TogetherPlan, 'notices'> {
  const atNight = opts.atNight !== false
  const eq = { ...EQUIPMENT, ...equipment }
  const caps: Record<Resource, number> = { burner: eq.burners, cooker: eq.cookers }
  const used: Record<Resource, Iv[]> = { burner: [], cooker: [] }
  const busy = new Map(crew.map((h) => [h.name, [] as Iv[]]))
  const load = new Map(crew.map((h) => [h.name, 0]))
  const serve = serveAt.getTime()
  const todo = dishes.filter((d) => d.steps.length).map((d) => ({ dish: d, k: d.steps.length - 1, deadline: serve,
    helper: null as string | null, left: d.steps.reduce((n, s) => n + stepMinutes(s), 0), ready: 0 }))
  const placed: Placed[] = []
  const leastOf = (names: string[]) => names.reduce((a, b) => (load.get(b)! < load.get(a)! ? b : a))

  function commit(ps: Part[], end: number, helper: string, dish: TogetherDish, stepId: string, safety: boolean, split: boolean, kind?: 'prep') {
    spans(ps).forEach(([p, os, oe], n) => {
      const s = end - os * MIN, e = end - oe * MIN
      for (const r of p.res) used[r].push([s, e])
      if (!p.passive) { busy.get(helper)!.push([s, e]); load.set(helper, load.get(helper)! + p.minutes) }
      placed.push({ id: `${dish.id}:${stepId}:${n}`, step_id: stepId, dish_id: dish.id, dish: dish.title, label: `${dish.title}: ${p.what}`,
        what: p.what, helper, start: s, end: e, minutes: p.minutes, passive: p.passive, kind: kind ?? p.part,
        split_of: split ? stepId : null, resource: p.res, safety,
        timer: p.timer ? { name: `${dish.title}: ${p.timer}`, minutes: p.minutes } as TogetherTimer : null })
    })
  }

  for (let open = todo.filter((t) => t.k >= 0); open.length; open = todo.filter((t) => t.k >= 0)) {
    const t = open.reduce((a, b) => (opts.pick ? cmpKey(opts.pick(b), opts.pick(a)) > 0 : b.deadline > a.deadline || (b.deadline === a.deadline && b.left > a.left)) ? b : a)
    const step = t.dish.steps[t.k]
    let ps = parts(step)
    const safety = step.safety.length > 0
    const able = crew.filter((h) => !(h.beginner && safety)).map((h) => h.name)
    if (!able.length) throw new Error(`"${step.text_en}" has a safety warning; add a helper who is not a beginner`)
    let end: number, helper: string
    if (ps.every((p) => p.passive)) {
      end = latest(ps, t.deadline, used, caps, null)
      helper = t.helper && able.includes(t.helper) ? t.helper : leastOf(able)
    } else {
      const ends = new Map(able.map((h) => [h, latest(ps, t.deadline, used, caps, busy.get(h)!)]))
      end = Math.max(...ends.values())
      const tied = able.filter((h) => ends.get(h) === end)
      const least = Math.min(...tied.map((h) => load.get(h)!))
      helper = t.helper && tied.includes(t.helper) && load.get(t.helper)! - least <= BALANCE_SLACK_MIN ? t.helper : leastOf(tied)
    }
    let start = end - ps.reduce((n, p) => n + p.minutes, 0) * MIN
    if (atNight && ps[0].part === 'start' && ps[1].stretch && night(start, tz)) {
      // a soak may run longer: put it to soak the evening before instead of in the night
      const first = latest(ps.slice(0, 1), evening(start, tz), used, caps, busy.get(helper)!)
      const longer = Math.floor((end - first) / MIN) - ps.slice(2).reduce((n, p) => n + p.minutes, 0)
      ps = [ps[0], { ...ps[1], minutes: longer, what: `${ps[1].timer} (passive, ≈ ${fmt(longer)}, from the evening)` }, ...ps.slice(2)]
      start = first - START_MIN * MIN
    }
    commit(ps, end, helper, t.dish, step.id, safety, ps.length > 1)
    if (t.k === t.dish.steps.length - 1) t.ready = end
    Object.assign(t, { k: t.k - 1, deadline: start, helper, left: t.left - stepMinutes(step) })
  }

  for (const t of todo) for (const p of t.dish.prep_ahead ?? []) { // its lead time before its step, never at night
    const mine = placed.filter((x) => x.dish_id === t.dish.id && x.step_id === p.step_id)
    const first = (mine.length ? mine : placed.filter((x) => x.dish_id === t.dish.id)).reduce((a, b) => (b.start < a.start ? b : a))
    let deadline = first.start - p.lead_min * MIN
    if (night(deadline - PREP_MIN * MIN, tz)) deadline = evening(deadline - PREP_MIN * MIN, tz)
    const ps: Part[] = [{ part: 'prep', what: `${lower(clean(p.text_en))} (at least ${fmt(p.lead_min)} before)`, minutes: PREP_MIN,
      passive: false, res: [], timer: null, stretch: false }]
    commit(ps, latest(ps, deadline, used, caps, busy.get(first.helper)!), first.helper, t.dish, p.id, false, false, 'prep')
    Object.assign(placed.at(-1)!, { for_step: p.step_id, lead_min: p.lead_min })
  }

  placed.sort((a, b) => a.start - b.start || a.end - b.end)
  const cooking = placed.filter((p) => p.kind !== 'prep')
  const warnings: string[] = []
  if (now && placed.length && placed[0].start < now.getTime()) {
    const late = placed.filter((p) => p.start < now.getTime()).length
    warnings.push(`The plan starts at ${hhmm(placed[0].start, tz)}, ${fmt(Math.floor((now.getTime() - placed[0].start) / MIN))} ago` +
      ` (${late} step${late > 1 ? 's' : ''} already due): start now and follow the live plan, or move the serving time.`)
  }
  const nightly = atNight ? placed.filter((p) => !p.passive && night(p.start, tz)) : []
  if (nightly.length) warnings.push(`${nightly.length} hands-on step${nightly.length > 1 ? 's' : ''} fall between ${NIGHT_FROM}:00 and ` +
    `0${NIGHT_TO}:00, the first at ${hhmm(nightly[0].start, tz)} (${nightly[0].label}).`)
  for (const t of todo) {
    const early = Math.floor((serve - t.ready) / MIN)
    if (early >= KEEP_WARM_MIN) warnings.push(`${t.dish.title} is ready at ${hhmm(t.ready, tz)}, ${fmt(early)} before serving: keep it covered and warm, or reheat gently.`)
  }
  const iso = (n: number) => new Date(n).toISOString()
  const timeline: TogetherItem[] = placed.map(({ start, end, ...p }) => ({ ...p, start_at: iso(start), end_at: iso(end) }))
  return {
    timeline,
    perHelper: Object.fromEntries(crew.map((h) => [h.name, timeline.filter((p) => p.helper === h.name)])),
    dishes: todo.map((t) => ({ id: t.dish.id, title: t.dish.title, ready_at: iso(t.ready) })),
    start_at: iso(cooking[0]?.start ?? serve), serve_at: serveAt.toISOString(), equipment: eq,
    crew: crew.map((h) => ({ name: h.name, beginner: !!h.beginner })), warnings,
  }
}
