// The credit line: who cooked, when, who wrote the translations, who edited. Recipes from before the backend
// set `credits` get a minimal line derived from what the recipe itself shows.
import type { Credits, Recipe } from '../types'

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

// "2026-12-17" → "Dec 17" (read as written, so the time zone cannot move the day)
export const shortDate = (iso: string) => `${MONTHS[Number(iso.slice(5, 7)) - 1]} ${Number(iso.slice(8, 10))}`

export function creditsOf(r: Recipe): Credits {
  // Recipes made before December 2026 were given this name when nobody typed one.
  if (r.credits) return r.credits.cook === 'Paati' ? { ...r.credits, cook: null } : r.credits
  return {
    cook: null, recorded_on: null, edited_by: [], edits: 0, confirmed: 0,
    translated_by: r.steps.some((s) => s.text_hi || s.text_ta) ? 'AI (model), checked by code' : null,
    source: r.mode === 'live' ? 'live' : 'video',
  }
}

export const cookOf = (r: Recipe) => creditsOf(r).cook ?? 'a home cook'

export function creditParts(r: Recipe): string[] {
  const c = creditsOf(r), cook = cookOf(r)
  return [
    `Recipe by ${cook}`,
    c.recorded_on ? `recorded ${shortDate(c.recorded_on)}` : c.source === 'live' ? 'recorded live' : 'from an uploaded video',
    ...(c.translated_by ? ['Hindi/Tamil text written by AI and checked by code'] : []),
    ...(c.confirmed ? [`${c.confirmed} ${c.confirmed === 1 ? 'amount' : 'amounts'} confirmed by ${c.cook ?? 'the cook'}`] : []),
    ...(c.edits ? [`edited by you (${c.edits} ${c.edits === 1 ? 'change' : 'changes'})`] : []),
  ]
}

export const creditLine = (r: Recipe) => creditParts(r).join(' · ')
