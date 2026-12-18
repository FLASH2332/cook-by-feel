// The WhatsApp recipe card: a 1080×1350 PNG drawn client-side on a canvas (no server, no image library).
// Layout is pure (text in, positions out, text width injected as `measure`) so it is unit-tested without a browser;
// `drawCard` paints a layout. Tamil and Devanagari go through the browser's own text shaping, using the bundled Anek fonts.
import { household, metric, stepText } from '../components/format'
import type { Ingredient, Lang, Recipe } from '../types'
import { creditLine, cookOf } from './credits'
import { drawQr, QUIET_MODULES } from './qr'

export const CARD_W = 1080
export const CARD_H = 1350
const PAD = 48, INNER = CARD_W - 2 * PAD
const HERO_H = 340, QR_BOX = 225, FOOTER_GAP = 24
export const FAMILY = '"Anek Latin Variable", "Anek Tamil Variable", "Anek Devanagari Variable", "Noto Sans", sans-serif'

export interface Font { px: number; weight: number }
export type Measure = (text: string, font: Font) => number

export const LABELS: Record<Lang, { ingredients: string; steps: string; more: (n: number) => string; tagline: string; estimated: string; scan: string }> = {
  en: { ingredients: 'Ingredients', steps: 'Steps', more: (n) => `+ ${n} more in the app`,
    tagline: "Paati's recipe · measured, not guessed", scan: 'Scan to cook along',
    estimated: 'Estimated amounts (~) are ranges worked out by code from her by-eye words.' },
  ta: { ingredients: 'தேவையான பொருட்கள்', steps: 'செய்முறை', more: (n) => `+ மேலும் ${n} செயலியில்`,
    tagline: 'பாட்டியின் சமையல் · அளந்தது, ஊகம் அல்ல', scan: 'ஸ்கேன் செய்து சேர்ந்து சமைக்கவும்',
    estimated: 'மதிப்பிடப்பட்ட அளவுகள் (~): பாட்டியின் கண்ணளவுச் சொற்களிலிருந்து கணினி கணக்கிட்ட வரம்புகள்.' },
  hi: { ingredients: 'सामग्री', steps: 'विधि', more: (n) => `+ ऐप में ${n} और`,
    tagline: 'Paati की रेसिपी · नापकर, अंदाज़े से नहीं', scan: 'स्कैन करके साथ पकाएँ',
    estimated: 'अनुमानित मात्राएँ (~): दादी के अंदाज़ वाले शब्दों से कोड द्वारा निकाली गई सीमाएँ।' },
}

// --- text measuring and wrapping ----------------------------------------------------------------

const graphemes = (s: string) => [...new Intl.Segmenter(undefined, { granularity: 'grapheme' }).segment(s)].map((x) => x.segment)

// Greedy wrap at spaces by measured width. A word wider than the line is broken between grapheme clusters, so a
// Tamil or Devanagari syllable (base + vowel signs + virama) is never cut apart.
export function wrapLines(text: string, maxW: number, measure: Measure, font: Font): string[] {
  const lines: string[] = []
  let cur = ''
  for (const word of text.split(/\s+/).filter(Boolean)) {
    const tryLine = cur ? `${cur} ${word}` : word
    if (measure(tryLine, font) <= maxW) { cur = tryLine; continue }
    if (cur) lines.push(cur)
    cur = ''
    if (measure(word, font) <= maxW) { cur = word; continue }
    for (const g of graphemes(word)) {
      if (cur && measure(cur + g, font) > maxW) { lines.push(cur); cur = '' }
      cur += g
    }
  }
  return cur ? [...lines, cur] : lines
}

// `text` cut (between grapheme clusters) until it plus "…" fits.
export function ellipsize(text: string, maxW: number, measure: Measure, font: Font): string {
  if (measure(text, font) <= maxW) return text
  const g = graphemes(text)
  while (g.length && measure(g.join('').trimEnd() + '…', font) > maxW) g.pop()
  return g.join('').trimEnd() + '…'
}

// At most `max` lines; if text was lost the last line ends with "…" and still fits.
export function wrapMax(text: string, maxW: number, measure: Measure, font: Font, max: number): string[] {
  const lines = wrapLines(text, maxW, measure, font)
  if (lines.length <= max) return lines
  return [...lines.slice(0, max - 1), ellipsize(`${lines[max - 1]}…`, maxW, measure, font)]
}

// --- content ----------------------------------------------------------------------------------------

export interface CardContent {
  title: string
  lang: Lang
  ingredients: { name: string; amount: string }[]
  steps: string[]
  credit: string
  cook: string
  url: string          // what the QR opens
  imageUrl: string | null
}

// "1 cup (200 g)", or "~30–50 g" for a range the code estimated from a by-eye phrase.
export function amountText(i: Ingredient): string {
  const a = i.amount, h = household(a), m = metric(a)
  const qty = h ? (m && m !== h ? `${h} (${m})` : h) : m ?? a.phrase ?? ''
  return (a.source === 'code' && !a.confirmed ? '~' : '') + qty + (a.to_taste && !qty ? 'to taste' : '')
}

export function cardContent(r: Recipe, lang: Lang, url: string): CardContent {
  return {
    title: r.title, lang, url, cook: cookOf(r), credit: creditLine(r),
    ingredients: r.ingredients.map((i) => ({ name: i.name, amount: amountText(i) })),
    steps: r.steps.map((s) => stepText(s, lang)),
    imageUrl: r.steps.find((s) => s.imageUrl)?.imageUrl ?? null,
  }
}

// --- layout -------------------------------------------------------------------------------------------

export interface TextItem { text: string; x: number; y: number; font: Font; color: string; align?: 'left' | 'right'; stretch?: number }
export interface CardLayout {
  texts: TextItem[]
  hero: { h: number }
  steps: { cx: number; cy: number; n: number }[]   // numbered discs
  divider: number
  qr: { x: number; y: number; side: number }
  shownIngredients: number
  shownSteps: number
  contentEnd: number   // y where the ingredients and steps stop; always above the footer divider
}

const T = { ink: '#2b2118', muted: '#7a6a58', brass: '#b9832f', jaggery: '#4a2410', white: '#ffffff' }
const lineH = (px: number) => Math.round(px * 1.32)
const base = (top: number, px: number) => top + Math.round(px * 0.95) // baseline of a line whose box starts at `top`

export function layoutCard(c: CardContent, measure: Measure, qrSize: number, hasPhoto: boolean): CardLayout {
  const L = LABELS[c.lang], texts: TextItem[] = []
  const put = (t: Omit<TextItem, 'y'> & { top: number }) => texts.push({ ...t, y: base(t.top, t.font.px) })
  const onPhoto = hasPhoto ? T.white : T.jaggery

  // hero: brand on top, the title above its bottom edge
  put({ text: 'ANDAAZ', x: PAD, top: 34, font: { px: 26, weight: 800 }, color: hasPhoto ? T.white : T.brass })
  const titleFont = { px: 64, weight: 800 }
  const title = wrapMax(c.title, INNER, measure, titleFont, 2)
  const titleTop = HERO_H - 28 - title.length * lineH(titleFont.px)
  title.forEach((t, n) => put({ text: t, x: PAD, top: titleTop + n * lineH(titleFont.px), font: titleFont, color: onPhoto }))

  // footer: text to the left of the QR square (quiet zone included, bottom-right corner); taller than the QR if the text is
  const side = qrSize
  const leftW = INNER - side - 32
  const footer: { text: string; font: Font; color: string; gap: number }[] = []
  for (const [text, font, color, max] of [
    [L.tagline, { px: 29, weight: 800 }, T.jaggery, 2],
    [L.scan, { px: 24, weight: 700 }, T.brass, 1],
    [c.credit, { px: 22, weight: 500 }, T.muted, 3],
    [L.estimated, { px: 21, weight: 500 }, T.muted, 2],
  ] as [string, Font, string, number][]) {
    wrapMax(text, leftW, measure, font, max).forEach((line, n, all) => footer.push({ text: line, font, color, gap: n === all.length - 1 ? 8 : 0 }))
  }
  const textH = footer.reduce((h, f) => h + lineH(f.font.px) + f.gap, 0)
  const footerTop = CARD_H - PAD - Math.max(side, textH)
  const divider = footerTop - FOOTER_GAP
  let fy = footerTop
  for (const f of footer) {
    put({ text: f.text, x: PAD, top: fy, font: f.font, color: f.color })
    fy += lineH(f.font.px) + f.gap
  }

  // content region between the hero and the footer: as many ingredients (≤ 8) and steps (≤ 3) as fit
  const rowFont = { px: 30, weight: 600 }, amountFont = { px: 28, weight: 700 }, stepFont = { px: 30, weight: 500 }
  const headFont = { px: 32, weight: 800 }
  const rows = c.ingredients.slice(0, 8)
  const stepLines = c.steps.slice(0, 3).map((s) => wrapMax(s, INNER - 68, measure, stepFont, 2))
  const stepBlock = (n: number) => stepLines.slice(0, n).reduce((h, l) => h + l.length * lineH(stepFont.px) + 12, 0)
  const room = divider - FOOTER_GAP - (HERO_H + 28)
  const height = (i: number, s: number) => lineH(headFont.px) + 8 + i * 40 + (c.ingredients.length > i ? 36 : 0)
    + (s ? 28 + lineH(headFont.px) + 8 + stepBlock(s) : 0)
  let i = rows.length, s = stepLines.length
  while ((i > 4 || s > 2) && height(i, s) > room) { if (i > 4) i--; else s-- }
  while (height(i, s) > room && (i > 1 || s > 0)) { if (s > 0) s--; else i-- }

  let y = HERO_H + 28
  put({ text: L.ingredients, x: PAD, top: y, font: headFont, color: T.brass })
  y += lineH(headFont.px) + 8
  for (const r of rows.slice(0, i)) {
    const amount = ellipsize(r.amount, INNER * 0.5, measure, amountFont)
    const aw = measure(amount, amountFont)
    put({ text: ellipsize(r.name, INNER - aw - 28, measure, rowFont), x: PAD, top: y, font: rowFont, color: T.ink })
    put({ text: amount, x: PAD + INNER, top: y, font: amountFont, color: T.jaggery, align: 'right' })
    y += 40
  }
  if (c.ingredients.length > i) {
    put({ text: L.more(c.ingredients.length - i), x: PAD, top: y, font: { px: 24, weight: 500 }, color: T.muted })
    y += 36
  }
  const discs: CardLayout['steps'] = []
  if (s) {
    y += 28
    put({ text: L.steps, x: PAD, top: y, font: headFont, color: T.brass })
    y += lineH(headFont.px) + 8
    stepLines.slice(0, s).forEach((lines, n) => {
      discs.push({ cx: PAD + 22, cy: y + 22, n: n + 1 })
      lines.forEach((t, k) => put({ text: t, x: PAD + 68, top: y + k * lineH(stepFont.px), font: stepFont, color: T.ink }))
      y += lines.length * lineH(stepFont.px) + 12
    })
  }
  return {
    texts, hero: { h: HERO_H }, steps: discs, divider, shownIngredients: i, shownSteps: s, contentEnd: y,
    qr: { x: CARD_W - PAD - side, y: CARD_H - PAD - side, side },
  }
}

// Whole pixels per module so the code stays sharp: QR_BOX px, never under 4 px per module.
export const qrModule = (modules: number) => Math.max(4, Math.floor(QR_BOX / (modules + 2 * QUIET_MODULES)))
export const qrSide = (modules: number) => (modules + 2 * QUIET_MODULES) * qrModule(modules)

// --- drawing ---------------------------------------------------------------------------------------------

export const canvasMeasure = (ctx: CanvasRenderingContext2D): Measure => (text, f) => {
  ctx.font = `${f.weight} ${f.px}px ${FAMILY}`
  return ctx.measureText(text).width
}

// Fonts load lazily by script; ask for the exact glyphs this card needs before measuring.
export async function loadCardFonts(texts: string[]) {
  const sample = texts.join(' ')
  await Promise.all([400, 600, 800].map((w) => document.fonts.load(`${w} 30px ${FAMILY}`, sample).catch(() => [])))
  await document.fonts.ready
}

export function loadImage(url: string): Promise<HTMLImageElement | null> {
  return new Promise((resolve) => {
    const img = new Image()
    img.crossOrigin = 'anonymous'   // the step pictures are presigned S3 URLs; the bucket's CORS rule allows this site
    img.onload = () => resolve(img)
    img.onerror = () => resolve(null)
    img.src = url
  })
}

function drawHero(ctx: CanvasRenderingContext2D, h: number, img: HTMLImageElement | null) {
  if (img) {
    ctx.save()
    ctx.beginPath(); ctx.rect(0, 0, CARD_W, h); ctx.clip()   // the picture is cropped to the hero, never spills over the text
    const s = Math.max(CARD_W / img.width, h / img.height)
    ctx.drawImage(img, (CARD_W - img.width * s) / 2, (h - img.height * s) / 2, img.width * s, img.height * s)
    const g = ctx.createLinearGradient(0, 0, 0, h)
    g.addColorStop(0, 'rgba(43,33,24,0.55)'); g.addColorStop(0.35, 'rgba(43,33,24,0.1)'); g.addColorStop(1, 'rgba(43,33,24,0.82)')
    ctx.fillStyle = g
    ctx.fillRect(0, 0, CARD_W, h)
    ctx.restore()
    return
  }
  // no picture: turmeric wash with a kolam dot lattice, like the app's signature dot line
  ctx.fillStyle = '#fbebc0'
  ctx.fillRect(0, 0, CARD_W, h)
  ctx.fillStyle = '#b9832f'
  for (let r = 0; r < 9; r++) for (let c = 0; c < 18; c++) {
    const x = 30 + c * 62 + (r % 2 ? 31 : 0), y = 20 + r * 38
    ctx.beginPath(); ctx.arc(x, y, 3.2, 0, Math.PI * 2); ctx.fill()
  }
  ctx.fillStyle = '#e3a018'
  ctx.beginPath(); ctx.arc(CARD_W - 150, h / 2 - 20, 92, 0, Math.PI * 2); ctx.fill()
  ctx.strokeStyle = '#4a2410'; ctx.lineWidth = 6
  ctx.beginPath(); ctx.arc(CARD_W - 150, h / 2 - 20, 118, 0, Math.PI * 2); ctx.stroke()
}

export function drawCard(ctx: CanvasRenderingContext2D, l: CardLayout, image: HTMLImageElement | null, matrix: boolean[][]) {
  ctx.fillStyle = '#fbf6ec'
  ctx.fillRect(0, 0, CARD_W, CARD_H)
  drawHero(ctx, l.hero.h, image)
  ctx.textBaseline = 'alphabetic'
  for (const d of l.steps) {
    ctx.fillStyle = '#e3a018'
    ctx.beginPath(); ctx.arc(d.cx, d.cy, 22, 0, Math.PI * 2); ctx.fill()
    ctx.fillStyle = T.jaggery; ctx.textAlign = 'center'; ctx.font = `800 26px ${FAMILY}`
    ctx.fillText(String(d.n), d.cx, d.cy + 9)
  }
  for (const t of l.texts) {
    ctx.font = `${t.font.weight} ${t.font.px}px ${FAMILY}`
    ctx.fillStyle = t.color
    ctx.textAlign = t.align ?? 'left'
    ctx.fillText(t.text, t.x, t.y)
  }
  ctx.fillStyle = '#eadfcd'
  ctx.fillRect(PAD, l.divider, INNER, 3)
  drawQr(ctx, matrix, l.qr.x, l.qr.y, qrModule(matrix.length))
}
