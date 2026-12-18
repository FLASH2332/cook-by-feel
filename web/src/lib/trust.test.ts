import { describe, expect, it } from 'vitest'
import { pongal } from '../demo/pongal'
import { quiet } from '../demo/quiet'
import { DISCLOSURE, disclosureText, isTranslated } from './disclosure'
import { elderFromUrl } from './elder'
import { selectProof } from './proof'
import { amountUncertainties, noticeUncertainty, stepIsUncertain, stepUncertainties, uncertaintyText } from './uncertainty'
import { verifiedLabel, verifiedSummary } from './verified'

const ing = (r: typeof pongal, id: string) => r.ingredients.find((i) => i.id === id)!

describe('uncertainty', () => {
  it('maps no_speech to calm copy in three languages and leaves other notices alone', () => {
    const u = noticeUncertainty('no_speech')!
    expect(uncertaintyText(u, 'en')).toContain("couldn't hear Paati")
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
    expect(verifiedLabel(v, 'en')).toBe('Verified by Paati (1 of 1 amounts confirmed by her)')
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

describe('proof selection', () => {
  it('a step shows its clip, quote and screen text', () => {
    const p = selectProof(pongal, { kind: 'step', id: 's1' })!
    expect([p.start_s, p.end_s, p.quote_check]).toEqual([0, 28, 'verified'])
    expect(p.title).toBe('Step 1')
  })
  it('marks an unverified quote', () => {
    const p = selectProof({ ...quiet, steps: quiet.steps.map((s) => (s.id === 's3' ? { ...s, quote: 'pathu nimisham' } : s)) }, { kind: 'step', id: 's3' })!
    expect(p.quote_check).toBe('unverified')
    expect(p.uncertain.map((u) => u.code)).toEqual(['quote_unverified'])
  })
  it('an ingredient shows its frame, source, confidence and nearby on-screen text', () => {
    const p = selectProof(pongal, { kind: 'ingredient', id: 'dal' })!
    expect([p.frame_s, p.source, p.confidence]).toEqual([20, 'code', 0.55])
    expect(p.uncertain[0].code).toBe('low_confidence')
    expect(selectProof(pongal, { kind: 'ingredient', id: 'rice' })!.screen).toEqual([]) // frame_s null
    expect(selectProof({ ...pongal, ingredients: pongal.ingredients.map((i) => (i.id === 'rice' ? { ...i, amount: { ...i.amount, frame_s: 13 } } : i)) }, { kind: 'ingredient', id: 'rice' })!.screen).toHaveLength(1)
  })
  it('nothing selected, nothing shown', () => {
    expect(selectProof(pongal, null)).toBeNull()
    expect(selectProof(pongal, { kind: 'step', id: 'nope' })).toBeNull()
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
