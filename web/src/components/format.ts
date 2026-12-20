import type { Amount, Ingredient, Lang, Source } from '../types'

export const SOURCE_LABEL: Record<Source, string> = {
  speech: 'said', video: 'seen', screen: 'on screen', paati: 'the cook', family: 'family', code: 'estimated by code', you: 'your version',
}

const FRACTIONS: [number, string][] = [[1 / 16, '1/16'], [1 / 8, '1/8'], [1 / 4, '¼'], [1 / 3, '⅓'], [1 / 2, '½'], [2 / 3, '⅔'], [3 / 4, '¾']]

// 0.125 → "1/8", 1.5 → "1½", 13.4 → "13"
export function num(n: number): string {
  const whole = Math.floor(n)
  const frac = n - whole
  if (frac < 0.03) return String(whole)
  if (whole < 10) {
    const hit = FRACTIONS.find(([v]) => Math.abs(v - frac) < 0.03)
    if (hit) return (whole ? String(whole) : '') + hit[1]
  }
  return n < 10 ? String(Math.round(n * 10) / 10) : String(Math.round(n))
}

const range = (a: number, b: number, f: (n: number) => string) => (a === b ? f(a) : `${f(a)}–${f(b)}`)

export function household(a: Amount): string | null {
  if (a.min === null || a.max === null || !a.unit) return null
  return `${range(a.min, a.max, num)} ${a.unit}`
}

// Unified metric: grams or millilitres, switching to kg / l from 1000 up.
export function metric(a: Pick<Amount, 'metric_min' | 'metric_max' | 'metric_unit'>): string | null {
  if (a.metric_min === null || a.metric_max === null || !a.metric_unit) return null
  const big = a.metric_max >= 1000
  const unit = big ? (a.metric_unit === 'g' ? 'kg' : 'l') : a.metric_unit
  const f = (n: number) => (big ? String(Math.round(n / 100) / 10) : num(n))
  return `${range(a.metric_min, a.metric_max, f)} ${unit}`
}

export const byEye = (i: Ingredient) => i.amount.phrase_key !== null && i.amount.phrase_key !== 'exact'

export const clock = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`

export const stepText = (s: { text_en: string; text_hi: string; text_ta: string }, lang: Lang) =>
  (lang === 'en' ? s.text_en : lang === 'hi' ? s.text_hi : s.text_ta) || s.text_en

const LANG_KEY = 'andaaz-lang'
export const savedLang = (): Lang => (localStorage.getItem(LANG_KEY) as Lang) || 'en'
export const saveLang = (l: Lang) => localStorage.setItem(LANG_KEY, l)

/** The ingredient's name in the chosen language, to show beside the English one; null for English or when unknown. */
export function otherName(i: { names?: { hi?: string; ta?: string }; local_names: string[] }, lang: Lang): string | null {
  if (lang === 'en') return null
  const script = lang === 'ta' ? /\p{Script=Tamil}/u : /\p{Script=Devanagari}/u
  return i.names?.[lang] ?? i.local_names.find((n) => script.test(n)) ?? null
}
