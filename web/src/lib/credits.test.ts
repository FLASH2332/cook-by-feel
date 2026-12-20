import { describe, expect, it } from 'vitest'
import { pongal } from '../demo/pongal'
import type { Recipe } from '../types'
import { creditLine, creditParts, shortDate } from './credits'
import { toJsonLd } from './export'

const withCredits = (c: Partial<NonNullable<Recipe['credits']>>): Recipe =>
  ({ ...pongal, credits: { ...pongal.credits!, ...c } })
const old: Recipe = { ...pongal, credits: undefined }

describe('creditLine', () => {
  it('names the cook, the date and who wrote the translations', () => {
    expect(creditLine(withCredits({ confirmed: 0 }))).toBe(
      'Recipe by a home cook · recorded Dec 17 · Hindi/Tamil text written by AI and checked by code')
  })
  it('adds confirmed amounts and your edits', () => {
    expect(creditLine(withCredits({ edits: 2, edited_by: ['family'], confirmed: 1 }))).toBe(
      'Recipe by a home cook · recorded Dec 17 · Hindi/Tamil text written by AI and checked by code · 1 amount confirmed by the cook · edited by you (2 changes)')
    expect(creditParts(withCredits({ edits: 1 })).at(-1)).toBe('edited by you (1 change)')
  })
  it('uses the name the uploader typed', () => {
    expect(creditLine(withCredits({ cook: 'Ammamma', confirmed: 0 }))).toMatch(/^Recipe by Ammamma · /)
  })
  it('derives a minimal line for recipes from before credits existed', () => {
    expect(creditLine(old)).toBe('Recipe by a home cook · from an uploaded video · Hindi/Tamil text written by AI and checked by code')
    expect(creditLine({ ...old, mode: 'live', steps: old.steps.map((s) => ({ ...s, text_hi: '', text_ta: '' })) }))
      .toBe('Recipe by a home cook · recorded live')
  })
  it('reads dates as written', () => {
    expect(shortDate('2026-01-05')).toBe('Jan 5')
  })
})

describe('credits in JSON-LD', () => {
  it('has author, datePublished and translator', () => {
    const j = toJsonLd(withCredits({ cook: 'Ammamma' }))
    expect(j.author).toEqual({ '@type': 'Person', name: 'Ammamma' })
    expect(j).toMatchObject({ datePublished: '2026-12-17', translator: { '@type': 'Organization', name: 'AI (model), checked by code' } })
    expect(j).not.toHaveProperty('contributor')
    expect(j.description).toContain('Ammamma')
  })
  it('names the family as contributor once they edited', () => {
    expect(toJsonLd(withCredits({ edits: 1 }))).toMatchObject({ contributor: { name: 'the family (edited)' } })
  })
  it('still has an author for old recipes, and no date', () => {
    const j = toJsonLd(old)
    expect(j.author.name).toBe('a home cook')
    expect(j).not.toHaveProperty('datePublished')
  })
})
