// Cook several recipes at once with ONE cook: TS port of backend/andaaz/multicook.py (demo mode; the fixture test
// multicook.test.ts keeps the two in step). together.schedule with one helper and a few "which dish next" rules;
// the shortest total wins. Right-justified, then shifted to start now or to be ready by a time.
import type { Equipment, Ingredient, PrepAhead, Recipe, TogetherItem } from '../types'
import { splitDishes } from './dishes'
import { EQUIPMENT, IST_MIN, fmt, hhmm, schedule, type Todo, type TogetherDish } from './together'

const MIN = 60000
const REF = Date.UTC(2030, 0, 1, 12, 0)
const YOU = [{ name: 'You', beginner: false }]
const KEEP_WARM_MIN = 15
const ACTION = /\b(chop|dice|slice|mince|peel|grate|grind|crush|wash|rinse|cut)\b/i
const DAMPED = ['spice', 'salt']

export interface BatchPart { dish: string; dish_id: string; step_id: string; amount: string }
export type ManyItem = TogetherItem & { batch?: BatchPart[] }
export interface ManyRecipe { id: string; title: string; servings: number; base_servings: number; ingredients: Ingredient[] }
export interface ManyPlan {
  mode: 'now' | 'ready_by'
  timeline: ManyItem[]
  dishes: { id: string; title: string; ready_at: string }[]
  start_at: string; serve_at: string; start_now_ready_at: string
  total_min: number; one_by_one_min: number; saved_min: number; feasible: boolean
  equipment: Equipment; warnings: string[]; prep_notes: string[]; notices: string[]
  recipes: ManyRecipe[]
}
export interface ManyRequest { recipes: { id: string; servings?: number }[]; startNow?: boolean; readyBy?: string; equipment?: Partial<Equipment> }

const num = (v: number) => String(Number(v.toPrecision(6)))
const range = (lo: number, hi: number, unit: string) => (lo === hi ? `${num(lo)} ${unit}` : `${num(lo)}–${num(hi)} ${unit}`)
const rnd = (v: number | null, d = 1) => (v === null ? null : Number(v.toFixed(d)))

// Amounts for `servings` people (andaaz/scaling.py: spice and salt grow slower than the pot).
export function scaleIngredients(r: Recipe, servings: number): Ingredient[] {
  const k = servings / r.servings
  return r.ingredients.map((i) => {
    const f = DAMPED.includes(i.category) ? k ** 0.75 : k, a = i.amount
    const m = (v: number | null) => (v === null ? null : v * f)
    return { ...i, amount: { ...a, min: rnd(m(a.min)), max: rnd(m(a.max)), count: rnd(m(a.count)),
      metric_min: rnd(m(a.metric_min), 0), metric_max: rnd(m(a.metric_max), 0) } }
  })
}

// Which dish to place next, going backwards: rule x dish order (most work left / latest deadline).
function rules(n: number): ((t: Todo) => number[])[] {
  const rank = (t: Todo, rot: number) => ((t.dish.index ?? 0) + rot) % n
  return Array.from({ length: n }, (_, rot) => [
    (t: Todo) => [t.deadline, t.left, -rank(t, rot)],
    (t: Todo) => [t.deadline, -t.left, -rank(t, rot)],
    (t: Todo) => [t.left, t.deadline, -rank(t, rot)],
  ]).flat()
}

const first = (tl: { start_at: string }[]) => Math.min(...tl.map((p) => Date.parse(p.start_at)))
const spanMin = (tl: { start_at: string }[]) => Math.ceil((REF - first(tl)) / MIN)
const sched = (dishes: TogetherDish[], eq: Partial<Equipment>, pick?: (t: Todo) => number[]) =>
  schedule(dishes, new Date(REF), YOU, eq, undefined, IST_MIN, { pick, atNight: false })

function best(dishes: TogetherDish[], eq: Partial<Equipment>) {
  let top: { score: [number, number]; res: ReturnType<typeof sched> } | null = null
  for (const pick of rules(dishes.length)) {
    const res = sched(dishes, eq, pick)
    const score: [number, number] = [REF - first(res.timeline), res.dishes.reduce((n, d) => n + REF - Date.parse(d.ready_at), 0)]
    if (!top || score[0] < top.score[0] || (score[0] === top.score[0] && score[1] < top.score[1])) top = { score, res }
  }
  return top!.res
}

const rid = (dishId: string) => dishId.split(':')[0] // a dish id is `${recipe id}:${dish}`

// Adjacent hands-on prep of two dishes with the same action on the same single ingredient becomes one step.
function batch(timeline: ManyItem[], recipes: Record<string, Recipe>): ManyItem[] {
  const info = new Map<string, [[string, string], string]>()
  for (const [rid, r] of Object.entries(recipes)) {
    const ings = r.ingredients, names = new Map(ings.map((i) => [i.id, (i.canonical ?? i.name).toLowerCase().replace(/s+$/, '')]))
    const amt = new Map(ings.map((i) => [i.id, i.amount.min !== null ? range(i.amount.min, i.amount.max!, i.amount.unit ?? '').trim() : i.amount.phrase ?? '']))
    for (const s of r.steps) {
      const id = s.ingredient_ids[0], m = ACTION.exec(s.text_en)
      if (s.ingredient_ids.length === 1 && m && names.has(id)) info.set(`${rid}|${s.id}`, [[m[1].toLowerCase(), names.get(id)!], amt.get(id)!])
    }
  }
  const t = (iso: string) => Date.parse(iso)
  const hands = timeline.filter((p) => !p.passive), drop = new Set<string>()
  hands.slice(1).forEach((b, n) => {
    const a = hands[n], ka = info.get(`${rid(a.dish_id)}|${a.step_id}`), kb = info.get(`${rid(b.dish_id)}|${b.step_id}`)
    if (drop.has(a.id) || !ka || !kb || ka[0][0] !== kb[0][0] || a.dish_id === b.dish_id || a.kind !== 'step' || b.kind !== 'step' || a.resource.length || b.resource.length) return
    const newEnd = t(a.start_at) + (a.minutes + b.minutes) * MIN
    const beforeB = timeline.filter((p) => p.dish_id === b.dish_id && p !== b && t(p.end_at) <= t(b.start_at)).map((p) => t(p.end_at))
    const inTheWay = timeline.some((p) => p.dish_id === a.dish_id && p !== a && t(a.end_at) <= t(p.start_at) && t(p.start_at) < newEnd)
    if ((beforeB.length && Math.max(...beforeB) > t(a.start_at)) || inTheWay) return
    a.batch ??= [{ dish: a.dish, dish_id: a.dish_id, step_id: a.step_id, amount: ka[1] }]
    a.batch.push({ dish: b.dish, dish_id: b.dish_id, step_id: b.step_id, amount: kb[1] })
    a.minutes += b.minutes
    a.end_at = new Date(newEnd).toISOString()
    a.what = `${ka[0][0]} ${ka[0][1]} for ` + a.batch.map((x) => (x.amount ? `${x.dish} (${x.amount})` : x.dish)).join(' and ')
    a.label = `${a.batch.map((x) => x.dish).join(' + ')}: ${a.what}`
    drop.add(b.id)
  })
  return timeline.filter((p) => !drop.has(p.id))
}

// recipes: scaled recipes (their own ingredients already scaled). Start now unless readyBy.
export function planMany(chosen: { id: string; recipe: Recipe; base_servings: number }[], equipment: Partial<Equipment>,
  now: Date, readyBy?: Date): Omit<ManyPlan, 'mode' | 'notices' | 'recipes'> {
  const eq = { ...EQUIPMENT, ...equipment }
  const seen: Record<string, number> = {}
  const dishes = chosen.flatMap((c) => [
    ...splitDishes(c.recipe).map((d) => {
      seen[d.title] = (seen[d.title] ?? 0) + 1
      return { id: `${c.id}:${d.id}`, title: seen[d.title] === 1 ? d.title : `${d.title} (${seen[d.title]})`, steps: d.steps, prep: d.prep_ahead } as TogetherDish & { prep: PrepAhead[] }
    })]).map((d, index) => ({ ...d, index }))
  const res = best(dishes, eq)
  const total = spanMin(res.timeline)
  const alone = dishes.reduce((n, d) => n + spanMin(sched([d], eq).timeline), 0)
  const serve = readyBy ? readyBy.getTime() : now.getTime() + total * MIN
  const delta = serve - REF
  const late = !!readyBy && serve - total * MIN < now.getTime()
  const iso = (ms: number) => new Date(ms).toISOString()
  const shift = (s: string) => iso(Date.parse(s) + delta)
  const byId = Object.fromEntries(chosen.map((c) => [c.id, c.recipe]))
  const timeline = batch(res.timeline.map((p) => ({ ...p })) as ManyItem[], byId)
    .map((p) => ({ ...p, start_at: shift(p.start_at), end_at: shift(p.end_at) }))
  const outDishes = res.dishes.map((d) => ({ id: d.id, title: d.title, ready_at: shift(d.ready_at) }))
  const warnings: string[] = []
  if (late) {
    const avail = Math.max(0, Math.floor((readyBy!.getTime() - now.getTime()) / MIN))
    warnings.push(`This needs ${fmt(total)} but only ${fmt(avail)} are left before ${hhmm(serve)}: start now and it is ready at ${hhmm(now.getTime() + total * MIN)}, or move the time later.`)
  }
  for (const d of outDishes) {
    const early = Math.floor((serve - Date.parse(d.ready_at)) / MIN)
    if (early >= KEEP_WARM_MIN) warnings.push(`${d.title} is ready ${fmt(early)} before the rest: keep it covered and warm.`)
  }
  return { timeline, dishes: outDishes, start_at: iso(REF - total * MIN + delta), serve_at: iso(serve), total_min: total,
    one_by_one_min: alone, saved_min: Math.max(0, alone - total), feasible: !late, equipment: eq,
    start_now_ready_at: iso(now.getTime() + total * MIN), warnings,
    prep_notes: dishes.flatMap((d) => d.prep.map((p) => `${d.title}: ${p.text_en.trim()} (at least ${fmt(p.lead_min)} before)`)) }
}
