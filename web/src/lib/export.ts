// Recipe and plan export: schema.org Recipe JSON-LD, plain text, iCalendar (RFC 5545), grocery search links,
// and a merged shopping list for several plans. Pure functions except `download`.
import { household, metric } from '../components/format'
import { cookOf, creditsOf } from './credits'
import type { Ingredient, Plan, Recipe, ShoppingItem, Step } from '../types'

// Mirrors backend andaaz/timeline.py step_minutes: stated/seen duration, else whistles × 3 + 10, else 5.
export function stepMinutes(s: Step): number {
  if (s.duration_min) return s.duration_min
  const w = s.cues.reduce((n, c) => n + (c.kind === 'whistle' ? c.count ?? 0 : 0), 0)
  return w ? w * 3 + 10 : 5
}

export function isoDuration(min: number): string {
  const h = Math.floor(min / 60), m = Math.round(min % 60)
  return `PT${h ? `${h}H` : ''}${m || !h ? `${m}M` : ''}`
}

// "1 cup (200 g) raw rice, Ponni raw rice" — household amount first, metric alongside, by-eye phrase kept.
export function ingredientLine(i: Ingredient): string {
  const a = i.amount, h = household(a), m = metric(a)
  const qty = h ? (m && m !== h ? `${h} (${m})` : h) : m ?? (a.phrase || '')
  const extra = [i.detail, a.phrase && a.phrase_key !== 'exact' && a.phrase !== qty ? `“${a.phrase}”` : null,
    a.source === 'code' && !a.confirmed ? 'estimated' : null, a.to_taste ? 'to taste' : null].filter(Boolean)
  return `${qty ? `${qty} ` : ''}${i.name}${extra.length ? `, ${extra.join(', ')}` : ''}`
}

const cueText = (s: Step) => s.cues.map((c) => c.text_en).join('; ')

// Credits as schema.org: author, datePublished, translator (the model) and contributor (the family, when they edited).
const creditsLd = (r: Recipe) => {
  const c = creditsOf(r)
  return {
    author: { '@type': 'Person', name: cookOf(r) },
    ...(c.recorded_on ? { datePublished: c.recorded_on } : {}),
    ...(c.translated_by ? { translator: { '@type': 'Organization', name: c.translated_by } } : {}),
    ...(c.edits ? { contributor: { '@type': 'Person', name: 'the family (edited)' } } : {}),
  }
}

export function toJsonLd(r: Recipe) {
  const total = r.steps.reduce((n, s) => n + stepMinutes(s), 0)
  return {
    '@context': 'https://schema.org',
    '@type': 'Recipe',
    name: r.title,
    description: `Cooked by eye by ${cookOf(r)}; amounts and steps written down by Andaaz from the video. `
      + 'Amounts marked “estimated” are ranges worked out from the by-eye phrases.',
    ...creditsLd(r),
    recipeYield: `${r.servings} servings`,
    totalTime: isoDuration(total),
    inLanguage: 'en',
    recipeIngredient: r.ingredients.map(ingredientLine),
    tool: r.utensils.map((u) => u.name),
    recipeInstructions: r.steps.map((s) => ({
      '@type': 'HowToStep', text: s.cues.length ? `${s.text_en} (${cueText(s)})` : s.text_en,
      ...(s.duration_min ? { timeRequired: isoDuration(s.duration_min) } : {}),
    })),
    ...(r.allergens.length ? { keywords: `contains ${r.allergens.map((a) => a.allergen).join(', ')}` } : {}),
  }
}

export function toText(r: Recipe): string {
  return [
    `# ${r.title}`, '', `Serves ${r.servings}. Cooked by eye by Paati, written down by Andaaz.`, '',
    '## Ingredients', ...r.ingredients.map((i) => `- ${ingredientLine(i)}`), '',
    '## Steps', ...r.steps.map((s, n) => `${n + 1}. ${s.text_en}${s.cues.length ? ` — ${cueText(s)}` : ''}`),
    ...(r.allergens.length ? ['', `Contains: ${r.allergens.map((a) => a.allergen).join(', ')}`] : []),
  ].join('\n')
}

// --- iCalendar (RFC 5545) ---------------------------------------------------------------

export interface CalEvent { uid: string; start: string; end: string; title: string; description?: string; alarmMin?: number }

export const icsEscape = (s: string) => s.replace(/[\\;,]/g, (c) => `\\${c}`).replace(/\r?\n/g, '\\n')

// Lines longer than 75 octets are folded: CRLF + one space, never splitting a UTF-8 character.
export function icsFold(line: string): string {
  const enc = new TextEncoder()
  const out: string[] = []
  let cur = '', size = 0
  for (const ch of line) {
    const n = enc.encode(ch).length
    if (size + n > 75) { out.push(cur); cur = ' '; size = 1 }
    cur += ch; size += n
  }
  return [...out, cur].join('\r\n')
}

const icsTime = (iso: string) => new Date(iso).toISOString().replace(/[-:]/g, '').replace(/\.\d{3}/, '')

export function toIcs(events: CalEvent[], now = new Date().toISOString()): string {
  const lines = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Andaaz//Plan//EN', 'CALSCALE:GREGORIAN', 'METHOD:PUBLISH']
  for (const e of events) {
    lines.push('BEGIN:VEVENT', `UID:${e.uid}`, `DTSTAMP:${icsTime(now)}`, `DTSTART:${icsTime(e.start)}`,
      `DTEND:${icsTime(e.end)}`, `SUMMARY:${icsEscape(e.title)}`)
    if (e.description) lines.push(`DESCRIPTION:${icsEscape(e.description)}`)
    lines.push('BEGIN:VALARM', 'ACTION:DISPLAY', `DESCRIPTION:${icsEscape(e.title)}`,
      `TRIGGER:${e.alarmMin ? `-${isoDuration(e.alarmMin)}` : 'PT0M'}`, 'END:VALARM', 'END:VEVENT')
  }
  lines.push('END:VCALENDAR')
  return lines.map(icsFold).join('\r\n') + '\r\n'
}

// One event per timeline item, named after the dish (a week can hold several), the reminder at its start.
export const planEvents = (p: Plan, recipeId: string): CalEvent[] => p.timeline.map((t, n) => ({
  uid: `${recipeId}-${t.start_at}-${n}@andaaz`, start: t.start_at, end: t.end_at,
  title: `${p.recipe.title}: ${t.label}`,
  description: [`${p.recipe.title} for ${p.recipe.servings}`, t.note].filter(Boolean).join('\n'),
}))

// --- "Add to Google Calendar" / Outlook links ----------------------------------------------
// They open the event form in the user's own signed-in browser, so Andaaz needs no OAuth. One link per event;
// nothing syncs back (a moved event in their calendar is not seen by Andaaz).

const query = (params: Record<string, string>) =>
  Object.entries(params).map(([k, v]) => `${k}=${encodeURIComponent(v)}`).join('&')
// Long links get cut by browsers and chat apps; the description is the part that can grow.
const short = (s = '', max = 800) => (s.length > max ? `${s.slice(0, max - 1)}…` : s)

// https://calendar.google.com/calendar/render?action=TEMPLATE&text=…&dates=START/END (UTC, YYYYMMDDTHHMMSSZ)
export const googleCalendarUrl = (e: CalEvent) => 'https://calendar.google.com/calendar/render?' +
  query({ action: 'TEMPLATE', text: e.title, dates: `${icsTime(e.start)}/${icsTime(e.end)}`, details: short(e.description) })

// Outlook.com deeplink (personal accounts); work accounts use outlook.office.com with the same parameters.
export const outlookCalendarUrl = (e: CalEvent, host = 'outlook.live.com') =>
  `https://${host}/calendar/0/deeplink/compose?` + query({
    path: '/calendar/action/compose', rru: 'addevent', subject: e.title,
    startdt: new Date(e.start).toISOString().replace(/\.\d{3}/, ''), enddt: new Date(e.end).toISOString().replace(/\.\d{3}/, ''),
    body: short(e.description),
  })

// --- Grocery search (links only, no ordering) --------------------------------------------

// URL patterns seen in public code; the sites could not be reached from the build machine to verify.
export const GROCERS: [string, (q: string) => string][] = [
  ['BigBasket', (q) => `https://www.bigbasket.com/ps/?q=${q}`],
  ['Blinkit', (q) => `https://blinkit.com/s/?q=${q}`],
  ['Zepto', (q) => `https://www.zeptonow.com/search?query=${q}`],
  ['Amazon Fresh', (q) => `https://www.amazon.in/s?k=${q}&i=nowstore`],
  ['JioMart', (q) => `https://www.jiomart.com/search/${q}`],
]

// Canonical English name, with the variety when the video showed one ("Ponni raw rice").
export function groceryQuery(item: ShoppingItem, ingredients: Ingredient[]): string {
  const detail = ingredients.find((i) => item.ingredient_ids.includes(i.id) && i.detail)?.detail?.replace(/\(.*?\)/g, '').trim()
  const name = item.name.toLowerCase()
  if (!detail) return name
  return detail.toLowerCase().includes(name) ? detail.toLowerCase() : `${detail.toLowerCase()} ${name}`
}

export const groceryLinks = (query: string) =>
  GROCERS.map(([name, url]) => ({ name, url: url(encodeURIComponent(query)) }))

// --- Shopping lists from several plans -----------------------------------------------------

const BIG: Record<string, [string, number]> = { kg: ['g', 1000], l: ['ml', 1000] }
const n1 = (v: number) => String(Math.round(v * 10) / 10)

function parse(s: string | null): [number, number, string] | null {
  const m = s?.match(/^(\d+(?:\.\d+)?)(?:–(\d+(?:\.\d+)?))? (\S+)$/)
  if (!m) return null
  const [unit, k] = BIG[m[3]] ?? [m[3], 1]
  return [Number(m[1]) * k, Number(m[2] ?? m[1]) * k, unit]
}

function add(a: string | null, b: string | null, big = false): string | null {
  if (a === null || b === null) return null
  const x = parse(a), y = parse(b)
  if (!x || !y || x[2] !== y[2]) return `${a} + ${b}`
  let [lo, hi, unit] = [x[0] + y[0], x[1] + y[1], x[2]]
  if (big && hi >= 1000 && (unit === 'g' || unit === 'ml')) { lo /= 1000; hi /= 1000; unit = unit === 'g' ? 'kg' : 'l' }
  return lo === hi ? `${n1(lo)} ${unit}` : `${n1(lo)}–${n1(hi)} ${unit}`
}

// Same name (case-folded) is added up when the units agree, else listed with " + "; metric only if every part has one.
export function mergeShopping(lists: ShoppingItem[][]): { name: string; amount: string; metric: string | null }[] {
  const out = new Map<string, { name: string; amount: string; metric: string | null }>()
  for (const s of lists.flat()) {
    const k = s.name.toLowerCase(), had = out.get(k)
    out.set(k, had ? { name: had.name, amount: add(had.amount, s.amount)!, metric: add(had.metric, s.metric, true) }
      : { name: s.name, amount: s.amount, metric: s.metric })
  }
  return [...out.values()]
}

export function download(filename: string, text: string, type: string) {
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob([text], { type }))
  a.download = filename
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 1000)
}
