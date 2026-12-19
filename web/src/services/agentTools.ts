// The sous-chef's tools that need the server: web search, videos, what Paati's video showed, past questions, and
// "check my dish". Demo mode (no VITE_API_URL) answers with small canned data, labelled as demo.
import { api, call } from '../api'
import type { Lang } from '../types'

export interface Source { title: string; url: string; snippet: string }
export interface Found { answer: string; results: Source[] }
export interface Video { id: string; title: string }
export interface VideoResult { videos: Video[]; searchUrl: string; configured: boolean }
export interface Past { at: string; recipe_id: string; title: string; question: string; reply: string }
export type Verdict = 'looks_right' | 'not_yet' | 'problem' | 'cant_tell'
export interface DishCheck {
  verdict: Verdict; see: string; compare: string; advice: string; problem: string | null
  limits: string; warnings: string[]; hadFrame: boolean; rescue: boolean
}

const DEMO_PAST = 'andaaz-demo-past'
const demoPast = (): Past[] => JSON.parse(localStorage.getItem(DEMO_PAST) ?? '[]')

export const webSearch = (query: string): Promise<Found> => api.demo
  ? Promise.resolve({ answer: 'Demo: most websites say hard-boiled eggs take 9 to 12 minutes in boiling water.',
      results: [{ title: 'Demo result (no search key in demo mode)', url: 'https://example.com/demo', snippet: query }] })
  : call('POST', '/agent/search', { query })

export const videosFor = (q: string): Promise<VideoResult> => api.demo
  ? Promise.resolve({ videos: [], searchUrl: `https://www.youtube.com/results?search_query=${encodeURIComponent(q)}`, configured: false })
  : call('GET', `/agent/videos?q=${encodeURIComponent(q)}`)

export const lookAtVideo = (id: string, question: string, stepId: string | null): Promise<{ text: string }> => api.demo
  ? Promise.resolve({ text: 'Demo: no transcript in demo mode.' })
  : call('POST', `/recipes/${id}/look`, { question, stepId })

export const pastList = async (q = ''): Promise<Past[]> => api.demo
  ? demoPast().filter((p) => !q || q.toLowerCase().split(/\W+/).some((w) => w.length > 2 && `${p.question} ${p.reply}`.toLowerCase().includes(w))).slice(0, 10)
  : (await call<{ items: Past[] }>('GET', `/agent/history?q=${encodeURIComponent(q)}`)).items

export async function pastSave(recipeId: string, question: string, reply: string): Promise<void> {
  if (api.demo) return localStorage.setItem(DEMO_PAST, JSON.stringify([
    { at: new Date().toISOString(), recipe_id: recipeId, title: '', question, reply }, ...demoPast()].slice(0, 30)))
  await call('POST', '/agent/history', { recipeId, question, reply })
}

export const pastClear = async (): Promise<void> => {
  if (api.demo) localStorage.removeItem(DEMO_PAST)
  else await call('DELETE', '/agent/history')
}

export const checkDish = (id: string, imageBase64: string, stepId: string | null, lang: Lang): Promise<DishCheck> => api.demo
  ? Promise.resolve({ verdict: 'cant_tell', see: 'Demo mode cannot look at photos.', compare: '', advice: 'Connect the app to the backend to try this.',
      problem: null, limits: "A photo can't show taste or whether meat or eggs are safely cooked.", warnings: [], hadFrame: false, rescue: false })
  : call('POST', `/recipes/${id}/check-dish`, { imageBase64, stepId, lang })
