import { describe, expect, it } from 'vitest'
import { pongal } from '../demo/pongal'
import { amountText, CARD_H, CARD_W, cardContent, ellipsize, type Font, LABELS, layoutCard, type Measure, qrModule, qrSide, wrapLines, wrapMax } from './card'

// Every character is half an em wide: enough to test wrapping and fitting without a browser.
const measure: Measure = (text, f: Font) => [...text].length * f.px * 0.5
const f = { px: 20, weight: 500 }   // 10 px per character

describe('wrapLines', () => {
  it('breaks at spaces by measured width', () => {
    expect(wrapLines('wash the rice and dal well', 100, measure, f)).toEqual(['wash the', 'rice and', 'dal well'])
  })
  it('breaks a word that is wider than the line between grapheme clusters', () => {
    const tamil = 'வணக்கம்வணக்கம்'                     // 14 code points, 6 clusters (வ ண க்  க ம் ...)
    const lines = wrapLines(tamil, 40, measure, f)
    expect(lines.join('')).toBe(tamil)
    for (const l of lines) expect(measure(l, f)).toBeLessThanOrEqual(40 + 20)  // one cluster may be wider than a code point
    for (const l of lines.slice(1)) expect(l.startsWith('்')).toBe(false)       // a virama never starts a line
  })
  it('handles empty text and keeps every word', () => {
    expect(wrapLines('', 100, measure, f)).toEqual([])
    expect(wrapLines('சாதம் வடிக்கவும் நெய் ஊற்றவும்', 100, measure, f).join(' ')).toBe('சாதம் வடிக்கவும் நெய் ஊற்றவும்')
  })
})

describe('ellipsize and wrapMax', () => {
  it('cuts to fit with an ellipsis', () => {
    expect(ellipsize('sakkarai pongal', 80, measure, f)).toBe('sakkara…')
    expect(ellipsize('pongal', 80, measure, f)).toBe('pongal')
  })
  it('keeps at most N lines and marks the loss on the last', () => {
    const out = wrapMax('one two three four five six seven eight', 80, measure, f, 2)
    expect(out).toHaveLength(2)
    expect(out[1].endsWith('…')).toBe(true)
    expect(measure(out[1], f)).toBeLessThanOrEqual(80)
    expect(wrapMax('one two', 80, measure, f, 2)).toEqual(['one two'])
  })
})

describe('amountText', () => {
  it('shows household and metric, and marks code estimates with ~', () => {
    const ing = (id: string) => pongal.ingredients.find((i) => i.id === id)!
    expect(amountText(ing('rice'))).toBe('1 cup (200 g)')
    expect(amountText(ing('dal'))).toBe('~30–50 g')
  })
})

describe('layoutCard', () => {
  const content = (lang: 'en' | 'ta' | 'hi' = 'en') => cardContent(pongal, lang, 'https://x.example/#/recipe/demo-pongal/cook')
  const lay = (lang: 'en' | 'ta' | 'hi' = 'en', photo = true) => layoutCard(content(lang), measure, qrSide(37), photo)

  it('fills the card and keeps content above the footer divider', () => {
    const l = lay()
    expect(l.contentEnd).toBeLessThanOrEqual(l.divider)
    expect(l.shownIngredients).toBeGreaterThanOrEqual(4)
    expect(l.shownSteps).toBeGreaterThanOrEqual(2)
    for (const t of l.texts) {
      expect(t.y).toBeGreaterThan(0)
      expect(t.y).toBeLessThan(CARD_H)
    }
  })
  it('puts the QR square inside the card, in the bottom-right corner', () => {
    const { qr } = lay()
    expect(qr.x + qr.side).toBeLessThanOrEqual(CARD_W)
    expect(qr.y + qr.side).toBeLessThanOrEqual(CARD_H)
    expect(qr.side).toBeGreaterThanOrEqual(200)
  })
  it('no text is wider than the card', () => {
    for (const t of lay('ta').texts) {
      const w = measure(t.text, t.font)
      expect(t.align === 'right' ? t.x - w : t.x + w).toBeGreaterThanOrEqual(0)
      expect(t.align === 'right' ? t.x : t.x + w).toBeLessThanOrEqual(CARD_W)
    }
  })
  it('drops steps before the footer, never overlaps it, when a recipe is long', () => {
    const r = { ...pongal, ingredients: [...pongal.ingredients, ...pongal.ingredients],
      steps: pongal.steps.map((s) => ({ ...s, text_en: s.text_en.repeat(6) })) }
    const l = layoutCard(cardContent(r, 'en', 'u'), measure, qrSide(37), true)
    expect(l.contentEnd).toBeLessThanOrEqual(l.divider)
    expect(l.texts.some((t) => t.text === LABELS.en.more(r.ingredients.length - l.shownIngredients))).toBe(true)
  })
  it('lists the footer lines: tagline, credit and the estimated-amounts disclosure', () => {
    const all = lay().texts.map((t) => t.text).join(' ')
    expect(all).toContain('measured, not guessed')
    expect(all).toContain('Recipe by a home cook')
    expect(all).toContain('Estimated amounts')
  })
  it('follows the recipe language for headings and steps', () => {
    const ta = lay('ta')
    expect(ta.texts.some((t) => t.text === LABELS.ta.ingredients)).toBe(true)
    expect(ta.texts.some((t) => t.text === LABELS.ta.steps)).toBe(true)
  })
})

describe('qr sizing', () => {
  it('uses whole pixels per module, never under 4', () => {
    expect(qrModule(37)).toBe(5)
    expect(qrSide(37)).toBe(225)
    expect(qrModule(177)).toBe(4)
  })
})
