// Per-dish views of a recipe whose video makes several dishes. Mirrors backend/andaaz/dishes.py.
import type { Ingredient, Recipe, Step } from '../types'

export interface DishView { id: string; title: string; steps: Step[]; ingredients: Ingredient[] }

export function splitDishes(r: Recipe): DishView[] {
  const dishes = r.dishes?.length ? r.dishes
    : [{ id: 'main', title: r.title, step_ids: r.steps.map((s) => s.id), ingredient_ids: r.ingredients.map((i) => i.id) }]
  return dishes.map((d) => ({
    id: d.id, title: d.title,
    steps: r.steps.filter((s) => d.step_ids.includes(s.id)),
    ingredients: r.ingredients.filter((i) => d.ingredient_ids.includes(i.id)),
  }))
}

// The recipe narrowed to one dish (titled after it); unknown or null id → the whole recipe.
export function forDish(r: Recipe, dishId: string | null): Recipe {
  const d = r.dishes?.find((x) => x.id === dishId)
  if (!d) return r
  const has = (id: string) => d.ingredient_ids.includes(id)
  return { ...r, title: d.title, steps: r.steps.filter((s) => d.step_ids.includes(s.id)), ingredients: r.ingredients.filter((i) => has(i.id)),
    allergens: r.allergens.map((a) => ({ ...a, ingredient_ids: a.ingredient_ids.filter(has) })).filter((a) => a.ingredient_ids.length) }
}
