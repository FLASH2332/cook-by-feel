import { describe, expect, it } from 'vitest'
import { pongal } from '../demo/pongal'
import { quiet } from '../demo/quiet'
import { DISCLOSURE, disclosureText, isTranslated } from './disclosure'
import { elderFromUrl } from './elder'
import { amountUncertainties, noticeUncertainty, stepIsUncertain, stepUncertainties, uncertaintyText } from './uncertainty'
import { verifiedLabel, verifiedSummary } from './verified'

const ing = (r: typeof pongal, id: string) => r.ingredients.find((i) => i.id === id)!

describe('uncertainty', () => {
  it('maps no_speech to calm copy in three languages and leaves other notices alone', () => {
    const u = noticeUncertainty('no_speech')!
    expect(uncertaintyText(u, 'en')).toContain("couldn't hear anyone")
    expect(uncertaintyText(u, 'hi')).not.toBe(uncertaintyText(u, 'ta'))
    expect(noticeUncertainty('This is 4x the original')).toBeNull()
  })
  it('flags weak step evidence', () => {
    expect(stepUncertainties({ flags: ['quote_unverified', 'bad_timestamp'] }).map((u) => u.code)).toEqual(['quote_unverified', 'bad_timestamp'])
    expect(stepUncertainties({ flags: [] })).toEqual([])
  })
  it('says why an amount is weak, quoting her phrase', () => {
    const low = amountUncertainties(ing(quiet, 'ghee'))
    expect(low[0].code).toBe('low_confidence')
    expect(low[0].text_en).toContain('“konjam”')
    expect(amountUncertainties(ing(quiet, 'jaggery'))[0].code).toBe('family_missing')
    expect(amountUncertainties(ing(pongal, 'salt'))[0].code).toBe('to_taste')
  })
  it('stays silent for confirmed and solid amounts', () => {
    expect(amountUncertainties(ing(pongal, 'ghee'))).toEqual([])
    expect(amountUncertainties(ing(pongal, 'rice'))).toEqual([])
  })
  it('tags a step when its flags or its ingredients are weak', () => {
    const byId = new Map(quiet.ingredients.map((i) => [i.id, i]))
    expect(stepIsUncertain(quiet.steps.find((s) => s.id === 's3')!, byId)).toBe(true)
    expect(stepIsUncertain(pongal.steps.find((s) => s.id === 's7')!, new Map(pongal.ingredients.map((i) => [i.id, i])))).toBe(false)
  })
})

describe('verifiedSummary', () => {
  it('counts only by-eye amounts, and those Paati answered', () => {
    const v = verifiedSummary(pongal)
    expect(v.confirmed.map((i) => i.id)).toEqual(['ghee'])
    expect(v.pending.map((i) => i.id)).toEqual(['dal', 'jaggery', 'cashew', 'salt'])
    expect(v.status).toBe('partial')
    expect(verifiedLabel(v, 'en')).toBe('Not yet verified: 4 amounts estimated')
  })
  it('is verified when nothing is pending', () => {
    const only = { ingredients: pongal.ingredients.filter((i) => i.id === 'ghee' || i.id === 'rice') }
    const v = verifiedSummary(only)
    expect(v.status).toBe('verified')
    expect(verifiedLabel(v, 'en')).toBe('Verified (1 of 1 amounts confirmed by the cook)')
  })
  it('needs nobody when every amount is exact', () => {
    expect(verifiedSummary({ ingredients: [ing(pongal, 'rice')] }).status).toBe('not_needed')
  })
  it('counts an unresolved amount as pending', () => {
    expect(verifiedSummary(quiet).pending.map((i) => i.id)).toContain('jaggery')
  })
})

describe('disclosure', () => {
  it('has text for every kind in every language', () => {
    for (const k of Object.keys(DISCLOSURE) as (keyof typeof DISCLOSURE)[]) {
      for (const l of ['en', 'hi', 'ta'] as const) expect(disclosureText(k, l).length).toBeGreaterThan(3)
    }
  })
  it('labels translated step text only', () => {
    expect(isTranslated({ text_hi: 'x', text_ta: '' }, 'hi')).toBe(true)
    expect(isTranslated({ text_hi: 'x', text_ta: '' }, 'ta')).toBe(false)
    expect(isTranslated({ text_hi: 'x', text_ta: 'y' }, 'en')).toBe(false)
  })
})

describe('elder URL override', () => {
  it('reads ?elder= from the query or the hash route', () => {
    expect(elderFromUrl('http://x/?elder=1#/recipe/a')).toBe(true)
    expect(elderFromUrl('http://x/#/recipe/a/cook?elder=0')).toBe(false)
    expect(elderFromUrl('http://x/#/recipe/a?dish=d&elder=1')).toBe(true)
    expect(elderFromUrl('http://x/#/recipe/a')).toBeNull()
  })
})
