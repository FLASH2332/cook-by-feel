import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const call = vi.fn()
vi.mock('../api', () => ({ api: { demo: false }, call: (...a: unknown[]) => call(...a) }))
import { resetUploads, uploads } from './uploads'

class FakeXhr {
  static last: FakeXhr; static fail = false
  upload: { onprogress?: (e: unknown) => void } = {}
  onload?: () => void; onerror?: () => void; status = 200; url = ''
  open(_m: string, url: string) { this.url = url; FakeXhr.last = this }
  send() {
    this.upload.onprogress?.({ lengthComputable: true, loaded: 42, total: 100 })
    queueMicrotask(() => (FakeXhr.fail ? this.onerror?.() : this.onload?.()))
  }
}
const file = new File(['x'], 'a.mp4')
const settle = () => new Promise((r) => setTimeout(r, 0))

beforeEach(() => { resetUploads(); FakeXhr.fail = false; call.mockReset(); vi.stubGlobal('XMLHttpRequest', FakeXhr)
  call.mockImplementation(async (_m: string, path: string) => path === '/recipes' ? { id: 'r1', uploadUrl: 'https://s3/put' } : {}) })
afterEach(() => vi.unstubAllGlobals())

describe('upload manager', () => {
  it('uploads, reports progress, asks the backend to process, then says it is reading', async () => {
    const seen: number[] = []
    uploads.subscribe(() => { const s = uploads.get(); if (s.phase === 'uploading') seen.push(s.pct) })
    uploads.start(file, true)
    expect(uploads.get().phase).toBe('uploading')
    await settle()
    expect(seen).toContain(42)
    expect(call).toHaveBeenCalledWith('POST', '/recipes/r1/process')
    expect(uploads.get()).toMatchObject({ phase: 'reading', id: 'r1' })
    expect(uploads.reading()).toEqual(['r1'])
    uploads.finished('r1')
    expect(uploads.get().phase).toBe('idle')
  })

  it('warns before leaving while bytes are being sent, and not after', async () => {
    const add = vi.spyOn(window, 'addEventListener'), remove = vi.spyOn(window, 'removeEventListener')
    uploads.start(file, true)
    expect(add.mock.calls.some((c) => c[0] === 'beforeunload')).toBe(true)
    await settle()
    expect(remove.mock.calls.some((c) => c[0] === 'beforeunload')).toBe(true)
  })

  it('shows a failure and retries to the same address without making a new recipe', async () => {
    FakeXhr.fail = true
    uploads.start(file, true)
    await settle()
    expect(uploads.get()).toMatchObject({ phase: 'failed' })
    FakeXhr.fail = false
    uploads.retry()
    await settle()
    expect(uploads.get().phase).toBe('reading')
    expect(call.mock.calls.filter((c) => c[1] === '/recipes').length).toBe(1)
  })
})
