// The "cook together" plan handed to the cook-along: /recipe/:id/cook?plan=<base64url JSON>.
// It carries the merged sequence (steps of several dishes and recipes, waiting steps split into parts),
// enough for the Cook page to show the right step and for togetherRun.replan to re-schedule live.
import type { CrewMember, Equipment, Resource, TogetherItem, TogetherPlan, TogetherTimer } from '../types'

export interface PlanStep {
  id: string                  // unique item id (`${dish_id}:${step_id}:${part}`), the key for progress
  step_id: string             // the recipe's step (or prep-ahead item) id
  recipe_id: string
  dish_id: string
  dish: string
  label: string               // "<dish>: <what this part does>"
  helper?: string
  planned_start: string       // ISO
  minutes: number
  passive: boolean
  kind: TogetherItem['kind']
  resource?: Resource[]
  timer?: TogetherTimer
  split_of?: string
  safety?: boolean
  for_step?: string           // prep: ready `lead_min` before this step
  lead_min?: number
}
export interface CookPlan { sequence: PlanStep[]; serve_at: string; equipment?: Equipment; crew?: CrewMember[] }

// dish ids are `${recipe_id}:${dish}` (handlers/together_routes.py)
const recipeOf = (dishId: string) => dishId.slice(0, dishId.lastIndexOf(':'))

export function toCookPlan(plan: Omit<TogetherPlan, 'notices'>): CookPlan {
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

export function encodePlan(plan: CookPlan): string {
  const bytes = new TextEncoder().encode(JSON.stringify(plan))
  return btoa(Array.from(bytes, (b) => String.fromCharCode(b)).join('')).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '')
}

export function decodePlan(param: string): CookPlan {
  const bin = atob(param.replace(/-/g, '+').replace(/_/g, '/'))
  return JSON.parse(new TextDecoder().decode(Uint8Array.from(bin, (c) => c.charCodeAt(0))))
}

// The cook-along link for a plan; the recipe in the path is the first dish's recipe.
export const cookLink = (plan: TogetherPlan) => {
  const cp = toCookPlan(plan)
  return `/recipe/${cp.sequence.find((s) => s.kind !== 'prep')?.recipe_id ?? ''}/cook?plan=${encodePlan(cp)}`
}
