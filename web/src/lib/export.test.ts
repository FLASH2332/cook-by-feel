import { describe, expect, it } from 'vitest'
import { pongal } from '../demo/pongal'
import {
  googleCalendarUrl, groceryLinks, groceryQuery, icsEscape, icsFold, ingredientLine, isoDuration, mergeShopping,
  outlookCalendarUrl, planEvents, toIcs, toJsonLd,
  toText,
} from './export'

const ing = (id: string) => pongal.ingredients.find((i) => i.id === id)!

describe('isoDuration', () => {
  it('writes ISO 8601 durations', () => {
    expect([0, 5, 60, 85, 1440].map(isoDuration)).toEqual(['PT0M', 'PT5M', 'PT1H', 'PT1H25M', 'PT24H'])
  })
})

describe('ingredientLine', () => {
  it('keeps household and metric amounts, variety, by-eye phrase and estimates', () => {
    expect(ingredientLine(ing('rice'))).toBe('1 cup (200 g) raw rice, Ponni raw rice')
    expect(ingredientLine(ing('dal'))).toBe('30–50 g moong dal, “oru kai”, estimated')
    expect(ingredientLine(ing('salt'))).toBe('1/16–1/8 tsp (0.4–0.8 g) salt, “oru chitikai”, estimated, to taste')
    expect(ingredientLine(ing('cardamom'))).toBe('2 pods cardamom')
  })
})

describe('toJsonLd', () => {
  it('is a schema.org Recipe', () => {
    const j = toJsonLd(pongal)
    expect(j['@context']).toBe('https://schema.org')
    expect(j['@type']).toBe('Recipe')
    expect(j.recipeYield).toBe('4 servings')
    expect(j.recipeIngredient).toHaveLength(pongal.ingredients.length)
    expect(j.recipeInstructions[1]).toEqual({ '@type': 'HowToStep',
      text: 'Wash the rice and dal, add water and pressure cook. (5 whistles)' })
    expect(j.recipeInstructions[0].timeRequired).toBe('PT3M')
    expect(j.totalTime).toBe('PT55M') // 3 + 25 + 10 + 5 + 5 + 2 + 5
    expect(j.keywords).toBe('contains milk, tree nuts')
    expect(JSON.parse(JSON.stringify(j)).name).toBe('Sakkarai pongal')
  })
})

describe('toText', () => {
  it('lists ingredients and numbered steps', () => {
    const t = toText(pongal)
    expect(t.startsWith('# Sakkarai pongal\n')).toBe(true)
    expect(t).toContain('- 1 cup (200 g) raw rice, Ponni raw rice')
    expect(t).toContain('2. Wash the rice and dal, add water and pressure cook. — 5 whistles')
  })
})

describe('ics', () => {
  it('escapes text values', () => {
    expect(icsEscape('a, b; c\\d\nnext')).toBe('a\\, b\\; c\\\\d\\nnext')
  })
  it('folds at 75 octets without splitting UTF-8 characters', () => {
    const folded = icsFold(`SUMMARY:${'அ'.repeat(40)}`)
    const enc = new TextEncoder()
    for (const l of folded.split('\r\n')) expect(enc.encode(l).length).toBeLessThanOrEqual(75)
    expect(folded.split('\r\n').slice(1).every((l) => l.startsWith(' '))).toBe(true)
    expect(folded.replace(/\r\n /g, '')).toBe(`SUMMARY:${'அ'.repeat(40)}`)
    expect(icsFold('short')).toBe('short')
  })
  it('writes a VEVENT with an alarm per item, in UTC, CRLF', () => {
    const ics = toIcs([{ uid: 'u1@andaaz', start: '2027-01-15T11:30:00+05:30', end: '2027-01-15T12:10:00+05:30',
      title: 'Melt jaggery, strain', alarmMin: 10 }], '2026-12-17T00:00:00Z')
    expect(ics).toContain('\r\nDTSTART:20270115T060000Z\r\nDTEND:20270115T064000Z\r\n')
    expect(ics).toContain('SUMMARY:Melt jaggery\\, strain')
    expect(ics).toContain('TRIGGER:-PT10M')
    expect(ics).toContain('DTSTAMP:20261217T000000Z')
    expect(ics.startsWith('BEGIN:VCALENDAR\r\nVERSION:2.0\r\n')).toBe(true)
    expect(ics.endsWith('END:VCALENDAR\r\n')).toBe(true)
    expect(ics.replace(/\r\n/g, '').includes('\n')).toBe(false)
  })
})

describe('grocery', () => {
  it('searches the variety when the video showed one', () => {
    const item = { name: 'rice', amount: '1 cup', metric: '200 g', ingredient_ids: ['rice'] }
    expect(groceryQuery(item, pongal.ingredients)).toBe('ponni raw rice')
    expect(groceryQuery({ ...item, name: 'jaggery', ingredient_ids: ['jaggery'] }, pongal.ingredients)).toBe('paagu vellam jaggery')
    expect(groceryQuery({ ...item, name: 'Ghee', ingredient_ids: ['ghee'] }, pongal.ingredients)).toBe('ghee')
    const links = groceryLinks('ponni raw rice')
    expect(links.map((l) => l.name)).toEqual(['BigBasket', 'Blinkit', 'Zepto', 'Amazon Fresh', 'JioMart'])
    expect(links[1].url).toBe('https://blinkit.com/s/?q=ponni%20raw%20rice')
  })
})

describe('mergeShopping', () => {
  it('adds same items with the same unit and keeps others apart', () => {
    const a = [{ name: 'rice', amount: '900 g', metric: '900 g', ingredient_ids: [] },
      { name: 'ghee', amount: '2 tbsp', metric: '30 ml', ingredient_ids: [] }]
    const b = [{ name: 'Rice', amount: '200–300 g', metric: '200–300 g', ingredient_ids: [] },
      { name: 'ghee', amount: '1 cup', metric: null, ingredient_ids: [] },
      { name: 'salt', amount: 'to taste', metric: null, ingredient_ids: [] }]
    expect(mergeShopping([a, b])).toEqual([
      { name: 'rice', amount: '1100–1200 g', metric: '1.1–1.2 kg' },
      { name: 'ghee', amount: '2 tbsp + 1 cup', metric: null },
      { name: 'salt', amount: 'to taste', metric: null },
    ])
    expect(mergeShopping([[{ name: 'milk', amount: '1.5 l', metric: '1.5 l', ingredient_ids: [] }],
      [{ name: 'milk', amount: '500 ml', metric: '500 ml', ingredient_ids: [] }]])[0])
      .toEqual({ name: 'milk', amount: '2000 ml', metric: '2 l' })
  })
})

describe('planEvents', () => {
  it('makes one event per timeline item with the dish and the appliance note', () => {
    const plan = { recipe: { ...pongal, servings: 18 }, shopping: [], timeline: [
      { step_id: 's2', label: 'Cook rice', start_at: '2027-01-15T11:00:00+05:30', end_at: '2027-01-15T11:40:00+05:30',
        kind: 'step' as const, note: '5 whistles ≈ 40 min in an open pot (estimate)' }] }
    expect(planEvents(plan, 'r1')).toEqual([{ uid: 'r1-2027-01-15T11:00:00+05:30-0@andaaz',
      start: '2027-01-15T11:00:00+05:30', end: '2027-01-15T11:40:00+05:30', title: 'Sakkarai pongal: Cook rice',
      description: 'Sakkarai pongal for 18\n5 whistles ≈ 40 min in an open pot (estimate)' }])
  })
})

describe('calendar links', () => {
  const e = { uid: 'u', start: '2027-01-15T04:00:00.000Z', end: '2027-01-15T04:30:00.000Z',
    title: 'Pongal: soak the rice & dal', description: 'For 18\nUse the brass pot' }

  it('builds a Google Calendar event form link in UTC', () => {
    const u = new URL(googleCalendarUrl(e))
    expect(u.origin + u.pathname).toBe('https://calendar.google.com/calendar/render')
    expect(Object.fromEntries(u.searchParams)).toEqual({ action: 'TEMPLATE', text: 'Pongal: soak the rice & dal',
      dates: '20270115T040000Z/20270115T043000Z', details: 'For 18\nUse the brass pot' })
  })

  it('builds an Outlook compose link', () => {
    const u = new URL(outlookCalendarUrl(e))
    expect(u.origin + u.pathname).toBe('https://outlook.live.com/calendar/0/deeplink/compose')
    expect(Object.fromEntries(u.searchParams)).toEqual({ path: '/calendar/action/compose', rru: 'addevent',
      subject: 'Pongal: soak the rice & dal', startdt: '2027-01-15T04:00:00Z', enddt: '2027-01-15T04:30:00Z',
      body: 'For 18\nUse the brass pot' })
    expect(outlookCalendarUrl(e, 'outlook.office.com')).toMatch(/^https:\/\/outlook\.office\.com\//)
  })

  it('keeps links short', () => {
    const long = googleCalendarUrl({ ...e, description: 'x'.repeat(5000) })
    expect(long.length).toBeLessThan(1100)
    expect(new URL(long).searchParams.get('details')).toMatch(/…$/)
  })
})
