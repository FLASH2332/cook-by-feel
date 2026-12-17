// Demo-mode backend: no network, canned data, labelled "Demo data" in the UI.
import type { Api } from '../api'
import type { LiveState, Question, RecipeState } from '../types'
import { pongal } from './pongal'

const wait = (ms: number) => new Promise((r) => setTimeout(r, ms))
const started = new Map<string, number>()
const STAGES = ['Getting the video ready', 'Listening and watching', 'Writing the recipe']

// Live demo: a question appears once the first segment is in, the next after it is answered.
const freshQuestions = (): Question[] => pongal.questions.map((q) => ({ ...q, phase: 'live', status: 'open', answer: null }))
let liveQuestions = freshQuestions()
const live = { segments: 0, answered: 0, finished: false }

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
      status: 'READY', stage: '', progress: { done: 6, total: 6 }, recipe: pongal, videoUrl: '/demo/pongal.mp4',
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
  async finishLive() { live.finished = true; started.set('demo-live', Date.now()) },
  async getAsk() {
    return { question: pongal.questions[1], recipeTitle: pongal.title, clipUrl: '/demo/pongal.mp4', start_s: 130, end_s: 160 }
  },
  async answerAsk() { await wait(300) },
  async festivals() {
    return [{ id: 'pongal-2027', name: 'Thai Pongal', date: '2027-01-15', defaultServings: 18, dishes: ['sakkarai pongal'] }]
  },
  async plan() { throw new Error('Plan is not available in demo mode yet') },
  async chat() {
    return { answer: 'In the video she stirs until it is thick and glossy, about 5 minutes on low heat.',
      citations: [{ start_s: 130, end_s: 160 }], safety: [] }
  },
  async stepAudio() { return null },
  async family() { return [{ name: 'katori', ml: 150, status: 'accepted', source: 'Paati, while cooking' }] },
  async proposeFamily() {},
  async updateFamily() {},
}
