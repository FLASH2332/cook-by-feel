// One client for the whole app. With no VITE_API_URL it runs against demo/mock.ts (labelled demo mode).
import type {
  Adjustment, Appliance, Aspect, AskView, ChatAnswer, EditChange, FamilyMeasure, Festival, Lang, LibraryItem, LiveState,
  PantryResult, Plan, RecipeState, Reference, RescueResult, TogetherPlan, TogetherRequest, UploadLimits,
} from './types'
import { mockApi } from './demo/mock'
import type { SousReply, SousRequest } from './lib/sousChef/types'
import { bearer, guestId, SIGN_IN_AGAIN, signInNeeded } from './lib/auth'

export interface Api {
  demo: boolean
  createRecipe(file: File, consent: boolean, cookName?: string): Promise<{ id: string }>
  getRecipe(id: string): Promise<RecipeState>
  // Live cooking: the cook's phone records short segments while she cooks.
  startLive(consent: boolean, cookName?: string): Promise<{ id: string }>
  uploadSegment(id: string, index: number, blob: Blob): Promise<void>
  getLive(id: string): Promise<LiveState>
  answerLive(id: string, questionId: string, answer: { text?: string; audio?: Blob }): Promise<void>
  laterLive(id: string, questionId: string): Promise<void>
  finishLive(id: string): Promise<void>
  // After-cooking questions, opened from a shared link (token is the only auth).
  getAsk(token: string): Promise<AskView>
  answerAsk(token: string, answer: { text?: string; audio?: Blob }): Promise<void>
  festivals(): Promise<Festival[]>
  plan(id: string, servings: number, serveAt: string, festivalId?: string, appliance?: Appliance): Promise<Plan>
  chat(id: string, text: string, stepId: string | null, lang: Lang): Promise<ChatAnswer>
  stepAudio(id: string, stepId: string, lang: Lang): Promise<string | null>
  speak(text: string): Promise<string | null> // a Tamil recording of the text, or null
  family(): Promise<FamilyMeasure[]>
  proposeFamily(name: string, ml: number): Promise<void>
  updateFamily(name: string, change: { status?: FamilyMeasure['status']; ml?: number }): Promise<void>
  // Recipe library and pantry from a photo (stretch).
  recipes(): Promise<LibraryItem[]>
  pantry(imageBase64: string): Promise<PantryResult>
  together(id: string, body: TogetherRequest): Promise<TogetherPlan>
  // Your version over the cook's, and adjustments learned from how it turned out.
  saveEdit(id: string, change: EditChange): Promise<void>
  revertEdit(id: string, editId: string): Promise<void>
  feedback(id: string, aspects: Aspect[], text: string): Promise<{ proposals: Adjustment[] }>
  learned(): Promise<Adjustment[]>
  updateLearned(adjId: string, change: { status?: 'proposed' | 'accepted' | 'rejected'; pct?: number }): Promise<void>
  // sous-chef: the cook-along agent (lib/sousChef)
  assist(id: string, req: SousRequest): Promise<SousReply>
  // Upload limits (MAX_VIDEO_MINUTES, MAX_UPLOAD_MB on the server) and pictures of ingredients and utensils.
  config(): Promise<UploadLimits>
  references(q: string, kind: 'ingredient' | 'utensil'): Promise<Reference[]>
  // Mistake rescue: "too salty, fix it"
  rescue(id: string, problem: string, lang: Lang, stepId: string | null, allergic: boolean): Promise<RescueResult>
}

const BASE = import.meta.env.VITE_API_URL as string | undefined

export const appKey = {
  get: () => sessionStorage.getItem('andaaz-key') ?? '',
  set: (k: string) => sessionStorage.setItem('andaaz-key', k),
}

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) { super(message); this.status = status }
}

// fetch rejects with a bare "Failed to fetch" when the phone is offline or the API is unreachable.
const offline = () => new ApiError(0, 'No connection to Andaaz. Check your internet and try again.')

export async function call<T>(method: string, path: string, body?: unknown): Promise<T> {
  // Signed in: the access token (renewed if it ran out). Otherwise a guest id. A stored app key still works.
  const token = await bearer().catch(() => { throw new ApiError(401, SIGN_IN_AGAIN) })
  const key = appKey.get()
  const res = await fetch(`${BASE}${path}`, {
    method,
    headers: { 'content-type': 'application/json', ...(key && { 'x-andaaz-key': key }),
      ...(token ? { authorization: `Bearer ${token}` } : { 'x-guest-id': guestId() }) },
    body: body === undefined ? undefined : JSON.stringify(body),
  }).catch(() => { throw offline() })
  const data = await res.json().catch(() => ({}))
  if (res.status === 401 && token) { signInNeeded(); throw new ApiError(401, SIGN_IN_AGAIN) }
  if (!res.ok) throw new ApiError(res.status, data.error ?? `Request failed (${res.status})`)
  return data as T
}

async function put(url: string, blob: Blob) {
  const res = await fetch(url, { method: 'PUT', body: blob }).catch(() => { throw offline() })
  if (!res.ok) throw new Error(`Upload failed (${res.status})`)
}

async function withAudio(path: string, answer: { text?: string; audio?: Blob }, extra: object = {}) {
  if (!answer.audio) return call<void>('POST', path, { ...extra, text: answer.text })
  const { uploadUrl, audioKey } = await call<{ uploadUrl: string; audioKey: string }>(
    'POST', `${path}/audio`, { ...extra, type: answer.audio.type })
  await put(uploadUrl, answer.audio)
  return call<void>('POST', path, { ...extra, audioKey })
}

const httpApi: Api = {
  demo: false,
  async createRecipe(file, consent, cookName) {
    const { id, uploadUrl } = await call<{ id: string; uploadUrl: string }>(
      'POST', '/recipes', { consent, filename: file.name, size: file.size, cookName })
    await put(uploadUrl, file)
    await call('POST', `/recipes/${id}/process`)
    return { id }
  },
  getRecipe: (id) => call('GET', `/recipes/${id}`),
  startLive: (consent, cookName) => call('POST', '/live', { consent, cookName }),
  async uploadSegment(id, index, blob) {
    const { uploadUrl } = await call<{ uploadUrl: string }>(
      'POST', `/live/${id}/segments`, { index, type: blob.type })
    await put(uploadUrl, blob)
    await call('POST', `/live/${id}/segments/${index}/done`)
  },
  getLive: (id) => call('GET', `/live/${id}`),
  answerLive: (id, questionId, answer) => withAudio(`/live/${id}/answer`, answer, { questionId }),
  laterLive: (id, questionId) => call('POST', `/live/${id}/later`, { questionId }),
  finishLive: (id) => call('POST', `/live/${id}/finish`),
  getAsk: (token) => call('GET', `/ask/${token}`),
  answerAsk: (token, answer) => withAudio(`/ask/${token}`, answer),
  festivals: () => call('GET', '/festivals'),
  plan: (id, servings, serveAt, festivalId, appliance) =>
    call('POST', `/recipes/${id}/plan`, { servings, serveAt, festivalId, appliance }),
  chat: (id, text, stepId, lang) => call('POST', `/recipes/${id}/chat`, { text, stepId, lang }),
  stepAudio: async (id, stepId, lang) =>
    (await call<{ url: string }>('GET', `/recipes/${id}/steps/${stepId}/audio?lang=${lang}`)).url,
  speak: async (text) => (await call<{ url: string | null }>('POST', '/speak', { text })).url,
  family: () => call('GET', '/family'),
  proposeFamily: (name, ml) => call('POST', '/family', { name, ml }),
  updateFamily: (name, change) => call('PATCH', `/family/${encodeURIComponent(name)}`, change),
  recipes: () => call('GET', '/recipes'),
  pantry: (imageBase64) => call('POST', '/pantry', { imageBase64 }),
  together: (id, body) => call('POST', `/recipes/${id}/together`, body),
  saveEdit: (id, change) => call('PATCH', `/recipes/${id}/edits`, change),
  revertEdit: (id, editId) => call('POST', `/recipes/${id}/edits/${editId}/revert`),
  feedback: (id, aspects, text) => call('POST', `/recipes/${id}/feedback`, { aspects, text }),
  learned: () => call('GET', '/family/learned'),
  updateLearned: (adjId, change) => call('PATCH', `/family/learned/${adjId}`, change),
  assist: (id, req) => call('POST', `/recipes/${id}/assist`, req),
  config: () => call('GET', '/config'),
  references: (q, kind) => call('GET', `/references?q=${encodeURIComponent(q)}&kind=${kind}`),
  rescue: (id, problem, lang, stepId, allergic) => call('POST', `/recipes/${id}/rescue`, { problem, lang, stepId, allergic }),
}

export const api: Api = BASE ? httpApi : mockApi
