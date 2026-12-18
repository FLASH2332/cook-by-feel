// The "cook together" plan handed to the cook-along: /recipe/:id/cook?plan=<base64url JSON>, encoded with
// cookState's encodePlan/decodePlan. It carries the merged sequence (steps of several dishes and recipes,
// waiting steps split into parts, prep ahead): enough for Cook to order its steps and for
// togetherRun.replan to re-schedule live.
import type { TogetherPlan } from '../types'
import { encodePlan, type CookPlan, type PlanItem } from './cookState'

export { decodePlan, encodePlan, type CookPlan } from './cookState'

// A sequence entry of a cook-together plan: the optional PlanItem fields it always has.
export type PlanStep = PlanItem & Required<Pick<PlanItem, 'id' | 'recipe_id' | 'dish_id' | 'label' | 'minutes' | 'kind'>>
export type TogetherCookPlan = Omit<CookPlan, 'sequence'> & { sequence: PlanStep[] }

export const isTogetherPlan = (p: CookPlan | null): p is TogetherCookPlan =>
  !!p?.sequence.length && p.sequence.every((s) => s.id && s.minutes !== undefined && s.dish_id)

// dish ids are `${recipe_id}:${dish}` (handlers/together_routes.py)
const recipeOf = (dishId: string) => dishId.slice(0, dishId.lastIndexOf(':'))

export function toCookPlan(plan: Omit<TogetherPlan, 'notices'>): TogetherCookPlan {
  return {
    serve_at: plan.serve_at, equipment: plan.equipment, crew: plan.crew,
    sequence: plan.timeline.map((p) => ({
      id: p.id, step_id: p.step_id, recipe_id: recipeOf(p.dish_id), dish_id: p.dish_id, dish: p.dish, label: p.label,
      helper: p.helper, planned_start: p.start_at, minutes: p.minutes, passive: p.passive, kind: p.kind,
      ...(p.resource.length && { resource: p.resource }), ...(p.timer && { timer: p.timer }),
      ...(p.split_of && { split_of: p.split_of }), ...(p.safety && { safety: true }),
      ...(p.for_step && { for_step: p.for_step, lead_min: p.lead_min }),
    })),
  }
}

// The cook-along link for a plan; the recipe in the path is the first cooking item's recipe.
export const cookLink = (plan: TogetherPlan) => {
  const cp = toCookPlan(plan)
  return `/recipe/${cp.sequence.find((s) => s.kind !== 'prep')?.recipe_id ?? ''}/cook?plan=${encodePlan(cp)}`
}
