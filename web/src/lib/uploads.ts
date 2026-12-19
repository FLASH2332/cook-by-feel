// Keeps a video upload alive while the person uses the rest of the app (a module, not a page, owns the bytes).
import { api, call } from '../api'

export type UploadState =
  | { phase: 'idle' }
  | { phase: 'uploading'; name: string; pct: number }
  | { phase: 'reading'; name: string; id: string }   // sent; the backend is reading the video
  | { phase: 'failed'; name: string; error: string }

let state: UploadState = { phase: 'idle' }
const listeners = new Set<() => void>()
let job: { file: File; consent: boolean; cook?: string; id?: string; url?: string; at?: number } | null = null
const processing = new Map<string, number>()   // recipe ids this browser sent and has not heard back about
const URL_LIFE_MS = 14 * 60 * 1000   // the upload address lasts 15 minutes

const set = (s: UploadState) => { state = s; listeners.forEach((l) => l()) }
const warn = (e: BeforeUnloadEvent) => { e.preventDefault(); e.returnValue = '' }

export const uploads = {
  get: () => state,
  subscribe(fn: () => void) { listeners.add(fn); return () => { listeners.delete(fn) } },
  /** Recipe ids still being read (dropped after 2 hours so a lost notice cannot keep polling forever). */
  reading: () => { const now = Date.now(); processing.forEach((t, id) => now - t > 7_200_000 && processing.delete(id)); return [...processing.keys()] },
  /** A notification for this recipe arrived: it is no longer being read. */
  finished(id: string) { processing.delete(id); if (state.phase === 'reading' && state.id === id) set({ phase: 'idle' }) },
  dismiss() { if (state.phase !== 'uploading') set({ phase: 'idle' }) },

  /** Start sending a checked video. Returns at once; watch `get()`. */
  start(file: File, consent: boolean, cook?: string) {
    if (state.phase === 'uploading') throw new Error('Another video is still being sent. Wait for it to finish, then add this one.')
    job = { file, consent, cook }
    void run()
  },
  /** After a failure: send the same file again (to the same address if it is still valid). */
  retry() { if (job && state.phase === 'failed') void run() },
}

function put(url: string, file: File, onPct: (n: number) => void): Promise<void> {
  return new Promise((resolve, reject) => {
    const x = new XMLHttpRequest()
    x.open('PUT', url)
    x.upload.onprogress = (e) => e.lengthComputable && onPct(Math.round((e.loaded / e.total) * 100))
    x.onload = () => (x.status >= 200 && x.status < 300 ? resolve() : reject(new Error(`Upload failed (${x.status})`)))
    x.onerror = () => reject(new Error('The upload was interrupted. Check your connection and try again.'))
    x.send(file)
  })
}

async function run() {
  const j = job!
  set({ phase: 'uploading', name: j.file.name, pct: 0 })
  window.addEventListener('beforeunload', warn)
  try {
    if (api.demo) {
      const r = await api.createRecipe(j.file, j.consent, j.cook)
      j.id = r.id
    } else {
      if (!j.id || !j.url || Date.now() - (j.at ?? 0) > URL_LIFE_MS) {
        // shortcut: a retry after the address ran out makes a new recipe (the old empty one stays, and counts for guests).
        const r = await call<{ id: string; uploadUrl: string }>('POST', '/recipes',
          { consent: j.consent, filename: j.file.name, size: j.file.size, cookName: j.cook })
        Object.assign(j, { id: r.id, url: r.uploadUrl, at: Date.now() })
      }
      await put(j.url!, j.file, (pct) => set({ phase: 'uploading', name: j.file.name, pct }))
      await call('POST', `/recipes/${j.id}/process`)
    }
    processing.set(j.id!, Date.now())
    set({ phase: 'reading', name: j.file.name, id: j.id! })
    if (job === j) job = null
  } catch (e) {
    set({ phase: 'failed', name: j.file.name, error: (e as Error).message })
  } finally {
    window.removeEventListener('beforeunload', warn)
  }
}

/** Test helper: forget everything. */
export function resetUploads() { state = { phase: 'idle' }; job = null; processing.clear() }
