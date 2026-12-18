// "Verified by Paati", computed in code from the data (never decided by a model).
// An amount "needed a question" when it was by eye (phrase not exact) or Paati answered it. It counts as confirmed when
// Paati confirmed it (source paati / confirmed). Exact amounts that were said or seen never needed her.
import type { Ingredient, Lang, Recipe } from '../types'

export interface VerifiedSummary {
  status: 'verified' | 'partial' | 'none' | 'not_needed'
  total: number              // M: amounts that needed Paati
  confirmed: Ingredient[]    // N of them she confirmed
  pending: Ingredient[]      // K: still estimated
}

const confirmedByPaati = (i: Ingredient) => i.amount.confirmed || i.amount.source === 'paati'
const needed = (i: Ingredient) => confirmedByPaati(i) || i.amount.to_taste || i.amount.min === null
  || (i.amount.phrase_key !== null && i.amount.phrase_key !== 'exact')

export function verifiedSummary(recipe: Pick<Recipe, 'ingredients'>): VerifiedSummary {
  const list = recipe.ingredients.filter(needed)
  const confirmed = list.filter(confirmedByPaati)
  const pending = list.filter((i) => !confirmedByPaati(i))
  const status = list.length === 0 ? 'not_needed' : pending.length === 0 ? 'verified' : confirmed.length === 0 ? 'none' : 'partial'
  return { status, total: list.length, confirmed, pending }
}

export function verifiedLabel(v: VerifiedSummary, lang: Lang): string {
  const n = v.confirmed.length, m = v.total, k = v.pending.length
  const L = {
    verified: [`Verified by Paati (${n} of ${m} amounts confirmed by her)`, `पाटी द्वारा पुष्ट (${m} में से ${n} मात्राएँ उन्होंने पक्की कीं)`, `பாட்டி உறுதிசெய்தது (${m} இல் ${n} அளவுகள்)`],
    not_yet: [`Not yet verified: ${k} amount${k === 1 ? '' : 's'} estimated`, `अभी पुष्टि नहीं: ${k} मात्राएँ अंदाज़े से`, `இன்னும் உறுதியாகவில்லை: ${k} அளவுகள் மதிப்பீடு`],
    not_needed: ['All amounts were said or exact', 'सभी मात्राएँ बोली गई या सटीक हैं', 'எல்லா அளவுகளும் சொல்லப்பட்டவை அல்லது துல்லியமானவை'],
  }
  const row = v.status === 'verified' ? L.verified : v.status === 'not_needed' ? L.not_needed : L.not_yet
  return row[{ en: 0, hi: 1, ta: 2 }[lang]]
}
