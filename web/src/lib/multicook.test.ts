import { describe, expect, it } from 'vitest'
import { feast } from '../demo/feast'
import { pongal } from '../demo/pongal'
import { splitDishes } from './dishes'
import fixture from './multicook.fixture.json'
import { planMany, scaleIngredients } from './togetherMany'
import type { Recipe } from '../types'

const MIN = 60000
const t = (iso: string) => new Date(iso).getTime()
const NOW = new Date('2027-01-15T11:30:00Z')
const pick = (r: Recipe) => ({ id: r.id, recipe: r, base_servings: r.servings })
const hands = (p: ReturnType<typeof planMany>) => p.timeline.filter((i) => !i.passive).sort((a, b) => t(a.start_at) - t(b.start_at))

describe('cook several recipes at once', () => {
  it('matches the Python plan (shared fixture)', () => {
    const p = planMany(fixture.input.recipes.map((r) => ({ id: r.id, recipe: r.recipe as unknown as Recipe, base_servings: 4 })),
      fixture.input.equipment, new Date(fixture.now))
    const start = t(p.start_at)
    expect({ total_min: p.total_min, one_by_one_min: p.one_by_one_min, feasible: p.feasible,
      items: p.timeline.map((i) => [i.id, (t(i.start_at) - start) / MIN, i.minutes, i.batch?.length ?? 0]).sort() }).toEqual(
      { ...fixture.expected, items: [...fixture.expected.items].sort() })
  })

  it('demo recipes: faster than one by one, one cook never has two hands-on parts at once, dishes named', () => {
    const p = planMany([pick(pongal), pick(feast)], {}, NOW)
    expect(p.total_min).toBeLessThan(p.one_by_one_min)
    expect(p.saved_min).toBe(p.one_by_one_min - p.total_min)
    const h = hands(p)
    h.slice(1).forEach((b, n) => expect(t(h[n].end_at)).toBeLessThanOrEqual(t(b.start_at)))
    expect(p.timeline.every((i) => i.dish && i.label.startsWith(`${i.dish}: `) || i.batch)).toBe(true)
    expect(t(p.start_at)).toBe(NOW.getTime())
  })

  it('keeps each dish in order and does another dish while one waits', () => {
    const p = planMany([pick(pongal), pick(feast)], {}, NOW)
    for (const r of [pongal, feast]) for (const d of splitDishes(r)) {
      const mine = p.timeline.filter((i) => i.dish_id === `${r.id}:${d.id}`).sort((a, b) => t(a.start_at) - t(b.start_at) || t(a.end_at) - t(b.end_at))
      const order = mine.map((i) => d.steps.findIndex((s) => s.id === i.step_id))
      expect(order).toEqual([...order].sort((a, b) => a - b))
    }
    const inside = (w: { dish_id: string; start_at: string; end_at: string }) =>
      hands(p).some((i) => i.dish_id !== w.dish_id && t(i.start_at) >= t(w.start_at) && t(i.start_at) < t(w.end_at))
    expect(p.timeline.filter((i) => i.passive).some(inside)).toBe(true)
  })

  it('ready by: right-justified; impossible: warns', () => {
    const by = new Date(NOW.getTime() + 4 * 60 * MIN)
    const p = planMany([pick(pongal), pick(feast)], {}, NOW, by)
    expect(p.feasible).toBe(true)
    expect(Math.max(...p.timeline.map((i) => t(i.end_at)))).toBe(by.getTime())
    const q = planMany([pick(pongal), pick(feast)], {}, NOW, new Date(NOW.getTime() + 5 * MIN))
    expect(q.feasible).toBe(false)
    expect(q.warnings[0]).toMatch(/only 5 min are left/)
  })

  it('one burner is never shared', () => {
    const p = planMany([pick(pongal), pick(feast)], { burners: 1 }, NOW)
    const on = p.timeline.filter((i) => i.resource.includes('burner'))
    on.forEach((a, n) => on.slice(n + 1).forEach((b) => expect(t(a.end_at) <= t(b.start_at) || t(b.end_at) <= t(a.start_at)).toBe(true)))
  })

  it('scales amounts for more people', () => {
    const two = scaleIngredients(pongal, pongal.servings * 2)
    expect(two[0].amount.min).toBeCloseTo(pongal.ingredients[0].amount.min! * 2, 0)
  })
})
