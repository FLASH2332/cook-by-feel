// Cooking several recipes at once, in the cook-along: one merged recipe whose steps are the cook's hands-on parts in
// plan order (every step knows its dish and its own recipe's video clip), a together-plan for the live replan, and the
// moves the cook-along makes when you finish a step: log it, start the dish's waiting timer, put the next steps in order.
// Pure: tested in cookMany.test.ts.
import type { Ingredient, Recipe, Step } from '../types'
import type { CookTimer, Session } from './cookState'
import type { TogetherCookPlan } from './planParam'
import { replan, type Progress } from './togetherRun'
import type { ManyItem, ManyPlan } from './togetherMany'

const MIN = 60000
const t = (iso: string) => new Date(iso).getTime()
export const DISH_COLORS = ['#b3412c', '#2f6f4f', '#2b5fa5', '#8a5a00', '#7a3b8f']
export const JOINT_COLOR = '#555'
const TIMER_WORD: Record<string, string> = { whistles: 'pressure cook', 'pressure drop': 'pressure release' }
const rid = (dishId: string) => dishId.split(':')[0] // a dish id is `${recipe id}:${dish}`
const cap = (s: string) => s.slice(0, 1).toUpperCase() + s.slice(1)

export interface ManySource { id: string; recipe: Recipe; videoUrl: string | null }
export interface DishContext { id: string; dish: string; servings: number; stepIds: string[] }
export interface Merged {
  recipe: Recipe                       // the merged recipe: its steps are the cook's parts, in plan order
  plan: TogetherCookPlan               // every part (hands-on and waiting) for togetherRun.replan
  primary: string                      // a real recipe id, for the API
  colors: Record<string, string>       // dish title -> colour
  sources: { id: string; title: string; servings: number }[]
}

// The step a part belongs to is its start; a wait runs after the part before it.
export function buildMerged(plan: ManyPlan, sources: ManySource[], id: string): Merged {
  const src = new Map(sources.map((s) => [s.id, s]))
  const titles = new Map(plan.dishes.map((d) => [d.id, d.title]))
  // A one-dish recipe goes by its dish's name, which tells two recipes of the same title apart ("Dal (2)").
  const called = (id: string, title: string) => { const mine = plan.dishes.filter((d) => rid(d.id) === id); return mine.length === 1 ? mine[0].title : title }
  const colors: Record<string, string> = {}
  plan.dishes.forEach((d, n) => { colors[d.title] = DISH_COLORS[n % DISH_COLORS.length] })
  const items = [...plan.timeline].sort((a, b) => t(a.start_at) - t(b.start_at) || t(a.end_at) - t(b.end_at))
  const stepOf = new Map<string, string>()          // plan item id -> merged step id that holds it
  const steps: Step[] = []
  const waits = new Map<string, { items: ManyItem[] }>()
  const lastStep = new Map<string, string>()        // `${dish}|${step}` -> the merged step of the latest hands-on part of that step
  for (const it of items) {
    const key = `${it.dish_id}|${it.step_id}`
    if (it.passive && lastStep.has(key)) {          // waits after the part before it
      const holder = lastStep.get(key)!
      stepOf.set(it.id, holder)
      waits.get(holder)!.items.push(it)
      continue
    }
    const s = src.get(rid(it.dish_id))!
    const rs = s.recipe.steps.find((x) => x.id === it.step_id)!
    const dishes = it.batch ? it.batch.map((b) => b.dish) : [it.dish]
    const label = dishes.join(' + ')
    const own = it.kind === 'finish' ? { text_en: `Then: ${it.what}`, text_hi: '', text_ta: '' }
      : it.batch ? { text_en: cap(it.what), text_hi: '', text_ta: '' } : { text_en: rs.text_en, text_hi: rs.text_hi, text_ta: rs.text_ta }
    const step: Step = { ...rs, ...own, id: it.id, duration_min: it.kind === 'step' && !it.batch ? rs.duration_min : null,
      ingredient_ids: (it.batch ? it.batch.flatMap((b) => src.get(rid(b.dish_id))!.recipe.steps.find((x) => x.id === b.step_id)!.ingredient_ids.map((x) => `${rid(b.dish_id)}:${x}`))
        : rs.ingredient_ids.map((x) => `${rid(it.dish_id)}:${x}`)),
      src: { recipe_id: rid(it.dish_id), step_id: it.step_id, video_url: s.videoUrl, dish: label } }
    steps.push(step)
    stepOf.set(it.id, it.id)
    lastStep.set(key, it.id)
    if (it.passive) waits.set(it.id, { items: [it] }) // a step that only waits ("let it cool") holds its own timer
    else waits.set(it.id, { items: [] })
  }
  // each step's waiting timer and what to do when it ends
  const byDish = new Map<string, Step[]>()
  for (const st of steps) for (const d of st.src!.dish.split(' + ')) byDish.set(d, [...(byDish.get(d) ?? []), st])
  for (const st of steps) {
    const w = waits.get(st.id)!.items
    if (!w.length) continue
    const minutes = w.reduce((n, x) => n + x.minutes, 0)
    const first = w[0], dish = titles.get(first.dish_id) ?? first.dish
    const word = TIMER_WORD[first.timer?.name.split(': ').slice(1).join(': ') ?? ''] ?? first.timer?.name.split(': ').slice(1).join(': ') ?? 'wait'
    const mine = byDish.get(dish) ?? []
    const follow = mine[mine.indexOf(st) + 1]?.id ?? st.id
    st.src!.wait = { name: `${dish}: ${word}`, minutes, follow }
  }
  const sequence = items.filter((it) => stepOf.has(it.id)).map((it) => {
    const holder = stepOf.get(it.id)!
    return { id: it.id, step_id: holder, recipe_id: id, dish_id: it.dish_id, dish: it.dish, label: it.label, helper: 'You',
      planned_start: it.start_at, minutes: it.minutes, passive: it.passive, kind: it.kind,
      ...(it.resource.length && { resource: it.resource }), ...(it.timer && { timer: it.timer }),
      split_of: holder, ...(it.safety && { safety: true }) }
  }) as TogetherCookPlan['sequence']
  const ingredients: Ingredient[] = plan.recipes.flatMap((r) => r.ingredients.map((i) => ({ ...i, id: `${r.id}:${i.id}`, name: `${i.name} (${called(r.id, r.title)})` })))
  const recipe: Recipe = {
    id, title: plan.recipes.map((r) => called(r.id, r.title)).join(' + '), servings: plan.recipes[0]?.servings ?? 1, duration_s: 0,
    ingredients, steps, questions: [], notices: [], demo: false, mode: 'upload', variants: [], screen_text: [],
    utensils: sources.flatMap((s) => s.recipe.utensils), prep_ahead: sources.flatMap((s) => s.recipe.prep_ahead.map((p) => ({ ...p, id: `${s.id}:${p.id}`, step_id: null, text_en: `${called(s.id, s.recipe.title)}: ${p.text_en}` }))),
    allergens: sources.flatMap((s) => s.recipe.allergens.map((a) => ({ allergen: a.allergen, ingredient_ids: a.ingredient_ids.map((x) => `${s.id}:${x}`) }))),
  }
  return { recipe, plan: { serve_at: plan.serve_at, equipment: plan.equipment, crew: [{ name: 'You' }], sequence },
    primary: sources[0].id, colors, sources: plan.recipes.map((r) => ({ id: r.id, title: called(r.id, r.title), servings: r.servings })) }
}

/** What the sous-chef's backend needs to describe every dish: real recipe ids, scaled servings and each dish's step ids in cooking order. */
export function contexts(m: Merged, order: Step[]): DishContext[] {
  return m.sources.map((s) => ({ id: s.id, dish: s.title, servings: s.servings,
    stepIds: order.filter((x) => x.src?.recipe_id === s.id).map((x) => x.id) }))
}

export const byOrder = <T extends { step: Step }>(steps: T[], order: string[] | undefined): T[] => {
  if (!order) return steps
  const rank = new Map(order.map((id, n) => [id, n]))
  return [...steps].sort((a, b) => (rank.get(a.step.id) ?? order.length) - (rank.get(b.step.id) ?? order.length))
}

/** What replan should see: finished steps with when, the current one started when the cook arrived on it. */
export function manyProgress(plan: TogetherCookPlan, doneAt: Record<string, number>, current: string | null, stepAt: number): Progress {
  const p: Progress = { done: {}, started: {} }
  for (const s of plan.sequence) {
    if (s.passive && s.step_id === s.id && s.step_id in doneAt) p.started[s.id] = new Date(doneAt[s.step_id]).toISOString() // a step that only waits
    else if (!s.passive && s.id in doneAt) p.done[s.id] = new Date(doneAt[s.id]).toISOString()
    else if (!s.passive && s.id === current) p.started[s.id] = new Date(stepAt).toISOString()
  }
  return p
}

/** The steps after the first `keep`, in the order the live plan wants them: a dish whose timer ended comes first. */
export function reorder(plan: TogetherCookPlan, order: string[], keep: number, doneAt: Record<string, number>, now: number): string[] {
  const r = replan(plan, manyProgress(plan, doneAt, null, now), new Date(now))
  const start = new Map(r.items.map((x) => [x.id, x.start]))
  // a part right after a wait of its own dish (the dal's mash after its whistles) goes ahead of other parts that are due
  const follows = new Set<string>()
  const prev = new Map<string, boolean>()
  for (const s of plan.sequence) { if (!s.passive && prev.get(s.dish_id)) follows.add(s.id); prev.set(s.dish_id, s.passive) }
  const rest = order.slice(keep).map((id, n) => ({ id, n }))
  rest.sort((a, b) => (start.get(a.id) ?? Infinity) - (start.get(b.id) ?? Infinity)
    || Number(!follows.has(a.id)) - Number(!follows.has(b.id)) || a.n - b.n)
  return [...order.slice(0, keep), ...rest.map((x) => x.id)]
}

/**
 * The cook moves on from the current step: log it as done, start its dish's waiting timer, and put the remaining steps
 * in the live plan's order. `next` is the session the reducer made; returns it with those changes.
 */
export function advance(prev: Session, next: Session, steps: { step: Step; dish: string | null }[], plan: TogetherCookPlan, now: number): Session {
  const left = steps[prev.step - 1]
  if (next.step !== prev.step + 1 || !left) return next
  const doneAt = { ...prev.doneAt, [left.step.id]: now }
  let timers = next.timers
  const w = left.step.src?.wait
  if (w && !timers.some((x) => x.label === w.name && x.startedAt + x.durationMin * MIN > now)) {
    const timer: CookTimer = { id: `${w.follow}-${now}`, label: w.name, durationMin: w.minutes, startedAt: now, pausedAt: null, alerted: false, step_id: w.follow, dish: left.dish }
    timers = [...timers.filter((x) => x.label !== w.name), timer]
  }
  const order = reorder(plan, prev.order ?? steps.map((x) => x.step.id), prev.step, doneAt, now)
  return { ...next, doneAt, timers, order }
}

/** Put one step in front of the one the cook is on (index `at`, from 0): nothing is skipped. */
export const jumpTo = (order: string[], at: number, id: string) => [...order.slice(0, at), id, ...order.slice(at).filter((x) => x !== id)]
