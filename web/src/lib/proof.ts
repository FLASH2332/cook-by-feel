// The "selected evidence": what to show in the proof pane for a selected step or ingredient. Pure.
import type { Ingredient, Recipe, Source, Step } from '../types'
import { amountUncertainties, stepUncertainties, type Uncertainty } from './uncertainty'

export type Selection = { kind: 'step' | 'ingredient'; id: string }

export interface Proof {
  kind: Selection['kind']
  id: string
  title: string
  start_s: number | null      // the clip (steps)
  end_s: number | null
  quote: string | null        // the cook's words, original script
  quote_check: 'verified' | 'unverified' | 'unchecked'   // steps are checked against the transcript by code; amounts are not
  frame_s: number | null      // a still of the amount / the step's first second
  imageUrl?: string
  screen: { t_s: number; text: string }[]
  source: Source | null
  confidence: number | null
  uncertain: Uncertainty[]
}

const NEAR_S = 3 // on-screen text this close to a frame belongs to it

export function selectProof(r: Recipe, sel: Selection | null): Proof | null {
  if (!sel) return null
  if (sel.kind === 'step') {
    const n = r.steps.findIndex((x) => x.id === sel.id)
    if (n < 0) return null
    const s: Step = r.steps[n]
    return { kind: 'step', id: s.id, title: `Step ${n + 1}`, start_s: s.start_s, end_s: s.end_s, quote: s.quote,
      quote_check: !s.quote ? 'unchecked' : s.flags.includes('quote_unverified') ? 'unverified' : 'verified',
      frame_s: s.start_s, imageUrl: s.imageUrl,
      screen: r.screen_text.filter((t) => t.t_s >= s.start_s && t.t_s < s.end_s),
      source: null, confidence: null, uncertain: stepUncertainties(s) }
  }
  const i: Ingredient | undefined = r.ingredients.find((x) => x.id === sel.id)
  if (!i) return null
  const f = i.amount.frame_s
  return { kind: 'ingredient', id: i.id, title: i.name, start_s: null, end_s: null, quote: i.amount.quote, quote_check: 'unchecked',
    frame_s: f, screen: f === null ? [] : r.screen_text.filter((t) => Math.abs(t.t_s - f) <= NEAR_S),
    source: i.amount.source, confidence: i.amount.confidence, uncertain: amountUncertainties(i) }
}
