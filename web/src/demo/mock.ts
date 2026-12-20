// Demo-mode backend: no network, canned data, labelled "Demo data" in the UI.
import type { Api } from '../api'
import { household, metric } from '../components/format'
import type { Appliance, FamilyMeasure, LiveState, Plan, Question, RecipeState, TimelineItem } from '../types'
import { pongal } from './pongal'
import { demoPantry } from './pantry'
import { feast } from './feast'
import { quiet } from './quiet'
import { splitDishes } from '../lib/dishes'
import { schedule } from '../lib/together'
import { personal, yoursApi } from './yours'
import { demoAssist } from '../lib/sousChef/demo'
import { demoRescue } from './rescue'

const wait = (ms: number) => new Promise((r) => setTimeout(r, ms))
const started = new Map<string, number>()
const STAGES = ['Getting the video ready', 'Listening and watching', 'Writing the recipe']

// Live demo: a question appears once the first segment is in, the next after it is answered.
const freshQuestions = (): Question[] => pongal.questions.map((q) => ({ ...q, phase: 'live', status: 'open', answer: null }))
let liveQuestions = freshQuestions()
const live = { segments: 0, answered: 0, finished: false }

const family: FamilyMeasure[] = [
  { name: 'katori', ml: 150, status: 'accepted', source: 'the cook, while cooking' },
  { name: 'karandi', ml: 15, status: 'proposed', source: 'the cook, answering a question' },
  { name: 'oru kai', ml: 45, status: 'proposed', source: 'a handful in the video' },
]

// Pongal row of backend andaaz/appliance.py (5 whistles): minutes per appliance; Instant Pot includes 20 min overhead.
const POT: Record<Exclude<Appliance, 'pressure_cooker'>, [number, string]> = {
  open_pot: [40, 'in an open pot (estimate)'], electric_cooker: [35, 'in an electric rice cooker (estimate)'],
  instant_pot: [32, 'in an Instant Pot (estimate): 12 min high pressure + ~20 min to pressurise and release'],
}

// Client-side plan: scale the fixture linearly and count back from serving time (backend rules: whistle
// steps N × 3 + 10 min, else 5 min; other appliances use the pongal row above).
function mockPlan(servings: number, serveAt: string, appliance: Appliance = 'pressure_cooker'): Plan {
  const k = servings / pongal.servings
  const x = (n: number | null) => (n === null ? null : n * k)
  const recipe = {
    ...pongal, servings,
    ingredients: pongal.ingredients.map((i) => ({ ...i, amount: { ...i.amount,
      min: x(i.amount.min), max: x(i.amount.max), metric_min: x(i.amount.metric_min), metric_max: x(i.amount.metric_max) } })),
  }
  const shopping = recipe.ingredients.filter((i) => i.canonical !== 'water').map((i) => ({
    name: i.name, amount: household(i.amount) ?? i.amount.phrase ?? '', metric: metric(i.amount), ingredient_ids: [i.id],
  }))
  const iso = (t: number) => new Date(t).toISOString()
  let end = new Date(serveAt).getTime()
  const steps: TimelineItem[] = []
  for (const s of [...pongal.steps].reverse()) {
    const whistles = s.cues.reduce((n, c) => n + (c.kind === 'whistle' ? c.count ?? 0 : 0), 0)
    const pot = whistles && appliance !== 'pressure_cooker' ? POT[appliance] : null
    const minutes = pot?.[0] ?? s.duration_min ?? (whistles ? whistles * 3 + 10 : 5)
    const start = end - minutes * 60000
    steps.unshift({ step_id: s.id, label: s.text_en, start_at: iso(start), end_at: iso(end), kind: 'step',
      note: pot && `${whistles} whistles ≈ ${pot[0]} min ${pot[1]}` })
    end = start
  }
  const prep: TimelineItem[] = pongal.prep_ahead.map((p) => ({
    step_id: p.step_id, label: p.text_en, start_at: iso(end - p.lead_min * 60000), end_at: iso(end), kind: 'prep',
  }))
  return { recipe, shopping, timeline: [...prep, ...steps], appliance }
}

export const mockApi: Api = {
  demo: true,
  async createRecipe() {
    started.set('demo-pongal', Date.now())
    return { id: 'demo-pongal' }
  },
  async getRecipe(id) {
    const t = (Date.now() - (started.get(id) ?? 0)) / 1000
    if (t < 6) {
      const stage = STAGES[Math.min(2, Math.floor(t / 2))]
      return { status: 'PROCESSING', stage, progress: { done: Math.floor(t), total: 6 }, recipe: null, videoUrl: null }
    }
    const state: RecipeState = {
      status: 'READY', stage: '', progress: { done: 6, total: 6 }, recipe: id === feast.id ? feast : id === quiet.id ? quiet : personal(pongal), videoUrl: '/demo/pongal.mp4',
    }
    return state
  },
  async startLive() {
    Object.assign(live, { segments: 0, answered: 0, finished: false })
    liveQuestions = freshQuestions()
    return { id: 'demo-live' }
  },
  async uploadSegment() { live.segments++; await wait(300) },
  async getLive() {
    const q = live.segments >= 1 ? liveQuestions.find((x) => x.status === 'open') ?? null : null
    const state: LiveState = {
      status: live.finished ? 'PROCESSING' : 'LIVE', segmentsDone: live.segments, segmentsTotal: live.segments,
      question: q, queued: liveQuestions.filter((x) => x.status === 'open').length, answered: live.answered,
    }
    return state
  },
  async answerLive(_id, questionId, answer) {
    const q = liveQuestions.find((x) => x.id === questionId)
    if (q) { q.status = 'answered'; q.answer = answer.text ?? '(voice answer)'; live.answered++ }
  },
  async laterLive(_id, questionId) {
    const q = liveQuestions.find((x) => x.id === questionId)
    if (q) q.status = 'skipped'
  },
  async finishLive() { live.finished = true; started.set('demo-live', Date.now()) },
  async getAsk() {
    return { question: pongal.questions[1], recipeTitle: pongal.title, clipUrl: '/demo/pongal.mp4', start_s: 130, end_s: 160 }
  },
  async answerAsk() { await wait(300) },
  async festivals() {
    return [
      { id: 'sunday-lunch', name: 'Sunday family lunch', date: '2026-12-20', defaultServings: 6, dishes: ['sambar', 'payasam'] },
      { id: 'christmas-2026', name: 'Christmas', date: '2026-12-25', defaultServings: 8, dishes: ['plum cake'] },
      { id: 'pongal-2027', name: 'Thai Pongal', date: '2027-01-15', defaultServings: 18, dishes: ['sakkarai pongal'] },
      { id: 'puthandu-2027', name: 'Puthandu (Tamil New Year)', date: '2027-04-14', defaultServings: 10, dishes: ['sakkarai pongal'] },
      { id: 'diwali-2027', name: 'Deepavali', date: '2027-10-29', defaultServings: 12, dishes: ['sakkarai pongal'] },
    ]
  },
  async plan(_id, servings, serveAt, _f, appliance) { return mockPlan(servings, serveAt, appliance) },
  async chat() {
    return { answer: 'In the video it is stirred until it is thick and glossy, about 5 minutes on low heat.',
      citations: [{ start_s: 130, end_s: 160 }], safety: [] }
  },
  async stepAudio() { return null },
  async speak() { return null },
  async family() { return family.map((m) => ({ ...m })) },
  async proposeFamily(name, ml) { family.push({ name, ml, status: 'proposed', source: 'added by you' }) },
  async updateFamily(name, change) { Object.assign(family.find((m) => m.name === name)!, change) },
  async recipes() {
    return [{ id: pongal.id, title: pongal.title, status: 'READY', servings: pongal.servings,
      created_at: '2026-12-14T09:30:00+05:30', demo: true },
      { id: feast.id, title: feast.title, status: 'READY', servings: feast.servings,
        created_at: '2026-12-12T18:00:00+05:30', demo: true },
      { id: quiet.id, title: quiet.title, status: 'READY', servings: quiet.servings,
        created_at: '2026-12-10T08:00:00+05:30', demo: true }]
  },
  async pantry() { await wait(1200); return demoPantry },
  // Cook together: the same scheduler as the backend, ported to TS, over the demo recipes.
  async together(id, { serveAt, crew, recipeIds = [], servings, equipment }) {
    const recipes = [id, ...recipeIds.filter((x) => x !== id)].map((x) => (x === feast.id ? feast : pongal))
    const dishes = recipes.flatMap((r) => splitDishes(r).map((d) => ({ ...d, id: `${r.id}:${d.id}` })))
    const big = servings && recipes.some((r) => servings / r.servings > 3)
    return { ...schedule(dishes, new Date(serveAt), crew, equipment, new Date()),
      notices: big ? ['More than 3x the original: cook in batches or a bigger vessel; check by the cues, not the clock.'] : [] }
  },
  ...yoursApi(pongal),
  // sous-chef: canned replies through the same time guard as the backend
  async assist(id, req) { await wait(400); return demoAssist(req, (id === feast.id ? feast : pongal).steps) },
  async rescue(_id, problem, _lang, _step, allergic) { await wait(300); return demoRescue(problem, allergic) },
  async config() { return { maxVideoMinutes: 30, maxUploadMb: 2048 } },
  // Demo mode has no network calls: a drawn placeholder, labelled as such.
  async references(q) {
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="320" height="200"><rect width="100%" height="100%" fill="#f3e6cf"/><text x="50%" y="50%" text-anchor="middle" font-family="sans-serif" font-size="18" fill="#7a4a1d">${q.replace(/[<&]/g, '')}</text></svg>`
    return [{ title: `${q} (demo picture)`, thumb: `data:image/svg+xml,${encodeURIComponent(svg)}`,
      url: `https://commons.wikimedia.org/w/index.php?search=${encodeURIComponent(q)}`, license: 'demo placeholder', author: 'Andaaz' }]
  },
}
