// Shared helpers for your version over the cook's and for feedback (kept apart from components for fast refresh).
import { createContext } from 'react'
import type { Adjustment, Recipe, YourIngredient, YourStep } from '../types'

export interface Ctx { recipeId: string; reload: () => void; paatis: boolean; canEdit: boolean }
export const YoursContext = createContext<Ctx>({ recipeId: '', reload: () => {}, paatis: false, canEdit: true })

export const pctText = (p: number) => `${p > 0 ? '+' : '−'}${Math.abs(p)}%`

// The cook's recipe: your edits swapped back for her originals. Family adjustments stay (they show a chip).
export function original(r: Recipe): Recipe {
  return {
    ...r,
    ingredients: r.ingredients.map((i: YourIngredient) =>
      i.yours?.amount ? { ...i, amount: i.yours.amount.original, yours: undefined, note: undefined } : { ...i, note: undefined }),
    steps: r.steps.map((s: YourStep) => {
      const out: YourStep = { ...s, yours: undefined, note: undefined }
      for (const [f, y] of Object.entries(s.yours ?? {})) out[f as 'text_en'] = y!.original
      return out
    }),
  }
}

// What a group's adjustment changes; same rule as backend andaaz/feedback.py targets().
export function targets(r: Recipe, group: Adjustment['group']): { id: string; name: string }[] {
  if (group === 'time') return r.steps.filter((s) => s.duration_min).map((s) => ({ id: s.id, name: 'cooking time' }))
  return r.ingredients.filter((i) => (group === 'liquid'
    ? i.category === 'liquid' || ['water', 'milk', 'coconut milk'].includes(i.canonical ?? '')
    : i.category === group)).map((i) => ({ id: i.id, name: i.name }))
}

export function describe(a: Adjustment) {
  return a.group === 'time' ? `cooking time ${pctText(a.pct)}` : `${a.names.join(', ')} ${pctText(a.pct)}`
}
