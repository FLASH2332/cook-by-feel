// find_swaps: the recipe's own substitutes for an ingredient (the model's words, allergens checked by code), as text.
import type { Recipe } from '../../types'

const norm = (s: string) => s.toLowerCase().replace(/[^\p{L}\p{N} ]/gu, ' ').replace(/\s+/g, ' ').trim()

export function swapsText(recipe: Pick<Recipe, 'ingredients'>, ingredient: string): string {
  const want = norm(ingredient)
  const ing = recipe.ingredients.find((i) => [i.name, ...(i.local_names ?? [])].some((n) => norm(n) === want))
    ?? recipe.ingredients.find((i) => [i.name, ...(i.local_names ?? [])].some((n) => want && (norm(n).includes(want) || want.includes(norm(n)))))
  if (!ing) return `"${ingredient}" is not in this recipe. No checked swaps; use web_search or general knowledge and say so.`
  if (!ing.substitutes?.length) return `No checked swap for ${ing.name} in this recipe. Use web_search or general knowledge and say so.`
  return `Swaps for ${ing.name} in this recipe (checked): ` + ing.substitutes.map((s) =>
    `${s.name}${s.ratio_note ? `, ${s.ratio_note}` : ''}${s.changes ? `; changes: ${s.changes}` : ''}${s.why ? `; why: ${s.why}` : ''}`
    + (s.allergens.length ? `; contains ${s.allergens.join(', ')}` : '') + (s.allergen_free_for.length ? `; free of ${s.allergen_free_for.join(', ')}` : '')).join(' | ')
}
