// Cook several recipes at once (POST /cook-many/plan). Demo mode computes the same plan in the browser.
import { api, call } from '../api'
import { planMany, scaleIngredients, type ManyPlan, type ManyRequest } from '../lib/togetherMany'
import type { Recipe } from '../types'

export type { ManyPlan, ManyRequest } from '../lib/togetherMany'

export async function planCookMany(req: ManyRequest): Promise<ManyPlan> {
  if (!api.demo) return call('POST', '/cook-many/plan', req)
  const now = new Date()
  const readyBy = req.startNow ? undefined : new Date(req.readyBy ?? '')
  const chosen = await Promise.all(req.recipes.map(async (x) => {
    const state = await api.getRecipe(x.id)
    if (!state.recipe) throw new Error('That recipe is not ready yet')
    const r = state.recipe, servings = x.servings ?? r.servings
    return { id: x.id, recipe: { ...r, servings, ingredients: scaleIngredients(r, servings) } as Recipe, base_servings: r.servings }
  }))
  const plan = planMany(chosen, req.equipment ?? {}, now, readyBy)
  return { ...plan, mode: readyBy ? 'ready_by' : 'now', notices: ['Demo plan, computed in your browser.'],
    recipes: chosen.map((c) => ({ id: c.id, title: c.recipe.title, servings: c.recipe.servings, base_servings: c.base_servings, ingredients: c.recipe.ingredients })) }
}

// The plan the cook-along runs (pages/CookManyRun.tsx): kept on this device so a reload keeps cooking.
const RUN = 'andaaz-cookmany-run'
export interface Run { id: string; plan: ManyPlan }
export const saveRun = (run: Run) => localStorage.setItem(RUN, JSON.stringify(run))
export const loadRun = (): Run | null => { try { return JSON.parse(localStorage.getItem(RUN) ?? 'null') } catch { return null } }

// What the Pick page remembers on this device.
const KEY = 'andaaz-cookmany-setup'
export interface Setup { burners: number; cookers: number }
export const loadSetup = (): Setup => { try { return { burners: 2, cookers: 1, ...JSON.parse(localStorage.getItem(KEY) ?? '{}') } } catch { return { burners: 2, cookers: 1 } } }
export const saveSetup = (s: Setup) => localStorage.setItem(KEY, JSON.stringify(s))
