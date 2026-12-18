// Demo-mode part for edits and feedback: a small copy of backend andaaz/edits.py + andaaz/feedback.py.
// Metric for an edited amount is only filled for g / ml / kg / l (the backend converts every unit by density).
import type { Api } from '../api'
import { targets } from '../components/personal'
import type { Adjustment, Aspect, EditChange, Recipe, YourIngredient, YourStep } from '../types'

interface Edit { id: string; target: EditChange['target']; item: string; field: string; value: EditChange['value']; reverted: boolean }
const edits: Edit[] = []
const learned: Adjustment[] = []
let next = 1

const CAP = 30
const DAY = 86400000
const ASPECTS: Record<Aspect, [Adjustment['group'], number, string]> = {
  too_sweet: ['sweetener', -15, 'too sweet'], not_sweet: ['sweetener', 15, 'not sweet enough'],
  too_salty: ['salt', -15, 'too salty'], bland: ['salt', 15, 'bland'],
  too_thick: ['liquid', 10, 'too thick'], too_thin: ['liquid', -10, 'too thin'],
  undercooked: ['time', 10, 'undercooked'], overcooked: ['time', -10, 'overcooked'],
}
const METRIC: Record<string, [number, 'g' | 'ml']> = { g: [1, 'g'], kg: [1000, 'g'], ml: [1, 'ml'], l: [1000, 'ml'] }
const live = (a: Adjustment) => a.status !== 'rejected' && Date.now() < Date.parse(a.expires_at)
const round = (x: number) => (x < 1 ? Math.round(x * 100) / 100 : x < 10 ? Math.round(x * 10) / 10 : Math.round(x))

export function personal(recipe: Recipe): Recipe {
  const r: Recipe = structuredClone(recipe)
  for (const e of edits.filter((x) => !x.reverted)) {
    const step = r.steps.find((s) => s.id === e.item) as YourStep | undefined
    const ing = r.ingredients.find((i) => i.id === e.item) as YourIngredient | undefined
    if (e.target === 'note') (step ?? ing)!.note = { id: e.id, text: e.value as string }
    else if (e.target === 'step' && step) {
      const f = e.field as 'text_en' | 'text_hi' | 'text_ta'
      step.yours = { ...step.yours, [f]: { id: e.id, original: step[f] } }
      step[f] = e.value as string
    } else if (ing) {
      const v = e.value as { min: number; max: number; unit: string }
      const m = METRIC[v.unit.toLowerCase()]
      ing.yours = { amount: { id: e.id, original: ing.amount } }
      ing.amount = { ...ing.amount, phrase: null, phrase_key: 'exact', count: null, ...v, source: 'you', to_taste: false,
        metric_min: m ? v.min * m[0] : null, metric_max: m ? v.max * m[0] : null, metric_unit: m ? m[1] : null, confidence: 1 }
    }
  }
  const on = learned.filter((a) => a.recipe_id === r.id && a.status === 'accepted' && live(a))
  for (const x of [...r.ingredients, ...r.steps] as (YourIngredient | YourStep)[]) {
    const mine = on.filter((a) => a.target_ids.includes(x.id))
    if (!mine.length) continue
    const pct = Math.max(-CAP, Math.min(CAP, mine.reduce((t, a) => t + a.pct, 0)))
    const mark = { pct, ids: mine.map((a) => a.id) }
    if ('amount' in x) {
      if (x.amount.min === null) continue
      for (const k of ['min', 'max', 'metric_min', 'metric_max'] as const) {
        const v = x.amount[k]
        if (v !== null) x.amount[k] = round(v * (1 + pct / 100))
      }
      x.amount.adjusted = mark
    } else {
      x.duration_min = Math.max(1, Math.round(x.duration_min! * (1 + pct / 100)))
      x.adjusted = mark
    }
  }
  return r
}

export const yoursApi = (recipe: Recipe): Pick<Api, 'saveEdit' | 'revertEdit' | 'feedback' | 'learned' | 'updateLearned'> => ({
  async saveEdit(_id, c) {
    for (const e of edits) if (e.target === c.target && e.item === c.id && e.field === c.field) e.reverted = true
    edits.push({ id: `e${next++}`, target: c.target, item: c.id, field: c.field, value: c.value, reverted: false })
  },
  async revertEdit(_id, editId) { edits.find((e) => e.id === editId)!.reverted = true },
  async feedback(_id, aspects) {
    const now = new Date()
    const proposals: Adjustment[] = []
    for (const aspect of aspects) {
      const [group, step, label] = ASPECTS[aspect]
      const hit = targets(recipe, group)
      const used = [...learned, ...proposals].filter((a) => a.recipe_id === recipe.id && a.group === group && live(a))
        .reduce((t, a) => t + a.pct, 0)
      const pct = Math.max(-CAP, Math.min(CAP, used + step)) - used
      if (!hit.length || !pct) continue
      proposals.push({ id: `a${next++}`, recipe_id: recipe.id, recipe_title: recipe.title, aspect, group,
        target_ids: hit.map((h) => h.id), names: [...new Set(hit.map((h) => h.name))], pct,
        reason: `You said ${label} on ${now.toLocaleDateString('en-US', { month: 'short', day: 'numeric' })}`,
        status: 'proposed', created_at: now.toISOString(), expires_at: new Date(+now + 90 * DAY).toISOString() })
    }
    learned.unshift(...proposals)
    return { proposals }
  },
  async learned() {
    return learned.map((a) => ({ ...a, status: Date.now() < Date.parse(a.expires_at) ? a.status : 'expired' }))
  },
  async updateLearned(adjId, change) {
    const a = learned.find((x) => x.id === adjId)!
    Object.assign(a, change)
    if (change.status === 'accepted') a.expires_at = new Date(Date.now() + 90 * DAY).toISOString()
  },
})
