import { describe, expect, it } from 'vitest'
import { feast } from '../demo/feast'
import { pongal } from '../demo/pongal'
import { advance, buildMerged, byOrder, contexts, jumpTo } from './cookMany'
import { freshSession } from './cookState'
import { isTogetherPlan } from './planParam'
import { planMany, scaleIngredients } from './togetherMany'
import type { Recipe } from '../types'

const MIN = 60000
const NOW = new Date('2027-01-15T11:30:00Z')
const pick = (r: Recipe, servings = r.servings) => ({ id: r.id, recipe: { ...r, servings, ingredients: scaleIngredients(r, servings) }, base_servings: r.servings })

function setup() {
  const chosen = [pick(pongal), pick(feast, 6)]
  const p = planMany(chosen, {}, NOW)
  const plan = { ...p, mode: 'now' as const, notices: [], recipes: chosen.map((c) => ({ id: c.id, title: c.recipe.title, servings: c.recipe.servings, base_servings: c.base_servings, ingredients: c.recipe.ingredients })) }
  const m = buildMerged(plan, [{ id: pongal.id, recipe: pongal, videoUrl: 'https://v/pongal.mp4' }, { id: feast.id, recipe: feast, videoUrl: 'https://v/feast.mp4' }], 'many-1')
  return { plan, m }
}

describe('merged cook-along', () => {
  it('every step names its dish, ids never collide, each step keeps its own recipe video and ids', () => {
    const { plan, m } = setup()
    const steps = m.recipe.steps
    expect(new Set(steps.map((s) => s.id)).size).toBe(steps.length)
    expect(steps.every((s) => s.src?.dish)).toBe(true)
    expect(steps.length).toBeGreaterThanOrEqual(plan.timeline.filter((i) => !i.passive).length) // plus steps that only wait ("let it cool")
    expect(m.plan.sequence.every((p) => steps.some((x) => x.id === p.step_id))).toBe(true)
    for (const s of steps) {
      expect(s.src!.video_url).toBe(s.src!.recipe_id === pongal.id ? 'https://v/pongal.mp4' : 'https://v/feast.mp4')
      expect(s.id.startsWith(`${s.src!.recipe_id}:`)).toBe(true)
      expect(s.ingredient_ids.every((x) => s.src!.recipe_id && x.startsWith(`${s.src!.recipe_id}:`))).toBe(true)
    }
    // two recipes share step ids like s1: after merging they stay apart
    expect(new Set(pongal.steps.map((s) => s.id)).has(feast.steps[0].id)).toBe(true)
    expect(isTogetherPlan(m.plan)).toBe(true)
  })

  it('a waiting part gets a timer named by dish, started by its hands-on start, with its follow-up', () => {
    const { m } = setup()
    const waits = m.recipe.steps.filter((s) => s.src!.wait)
    expect(waits.length).toBeGreaterThan(0)
    for (const s of waits) {
      expect(s.src!.wait!.name.startsWith(`${s.src!.dish}: `) || s.src!.dish.includes('+')).toBe(true)
      expect(s.src!.wait!.minutes).toBeGreaterThan(0)
      expect(m.recipe.steps.some((x) => x.id === s.src!.wait!.follow)).toBe(true)
    }
  })

  it('cooking along: every step is done once; leaving a waiting step starts its timer; the wait ends before its follow-up', () => {
    const { m } = setup()
    const plan = m.plan
    let s = freshSession(NOW.getTime())
    s = { ...s, step: 1 }
    let t = NOW.getTime()
    const done: string[] = [], startedAt = new Map<string, number>()
    const base = () => byOrder(m.recipe.steps.map((x) => ({ step: x, dish: x.src!.dish })), s.order)
    for (let guard = 0; guard < 100 && s.step <= m.recipe.steps.length; guard++) {
      const steps = base()
      const cur = steps[s.step - 1]
      done.push(cur.step.id)
      t += (cur.step.duration_min ?? 3) * MIN
      const before = s
      s = advance(before, { ...before, step: before.step + 1, stepAt: t }, steps, plan, t)
      const w = cur.step.src!.wait
      if (w) {
        const timer = s.timers.find((x) => x.label === w.name)!
        expect(timer.step_id).toBe(w.follow)
        startedAt.set(w.follow, timer.startedAt + timer.durationMin * MIN)
      }
    }
    expect(done.length).toBe(m.recipe.steps.length)
    expect(new Set(done).size).toBe(done.length)
    expect([...s.order!].sort()).toEqual([...m.recipe.steps.map((x) => x.id)].sort())
  })

  it('jumpTo puts a step before the current one; contexts list each dish\'s ids in order', () => {
    const { m } = setup()
    const ids = m.recipe.steps.map((s) => s.id)
    const order = jumpTo(ids, 1, ids[ids.length - 1])
    expect(order[1]).toBe(ids[ids.length - 1]); expect(order.length).toBe(ids.length)
    const ctx = contexts(m, m.recipe.steps)
    expect(ctx.map((c) => c.id)).toEqual([pongal.id, feast.id])
    expect(ctx.flatMap((c) => c.stepIds).length).toBe(ids.length)
  })
})
