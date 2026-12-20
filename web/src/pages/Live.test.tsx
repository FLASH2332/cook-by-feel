// @vitest-environment jsdom
// A long session: the phone stops at the server's limit instead of sending pieces that are refused forever.
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, expect, it, vi } from 'vitest'
import { api } from '../api'
import Live, { MAX_SEGMENTS } from './Live'

vi.mock('../lib/speech', () => ({ audio() {}, chime() {}, hasVoice: () => false, pickMime: () => '', speak() {}, useWakeLock() {} }))
afterEach(() => { cleanup(); vi.useRealTimers(); vi.unstubAllGlobals(); vi.restoreAllMocks() })

it('stops after the last piece the server takes, and says so', async () => {
  vi.useFakeTimers()
  class Recorder {
    state = 'inactive'; mimeType = 'video/webm'; ondataavailable = null; onstop = () => {}
    start() { this.state = 'recording' }
    stop() { this.state = 'inactive'; this.onstop() }
  }
  vi.stubGlobal('MediaRecorder', Recorder)
  vi.stubGlobal('navigator', { ...navigator, mediaDevices: { getUserMedia: async () => ({ getTracks: () => [] }) } })
  vi.spyOn(api, 'startLive').mockResolvedValue({ id: 'x' })
  vi.spyOn(api, 'getLive').mockRejectedValue(new Error('not needed'))
  const sent = vi.spyOn(api, 'uploadSegment').mockResolvedValue(undefined as never)
  render(<MemoryRouter><Live /></MemoryRouter>)
  fireEvent.click(screen.getByRole('checkbox'))
  await act(async () => { fireEvent.click(screen.getByText('Start camera')); await vi.advanceTimersByTimeAsync(10) })
  await act(async () => { await vi.advanceTimersByTimeAsync(60_000 * (MAX_SEGMENTS + 5)) })
  expect(sent.mock.calls.map((c) => c[1])).toEqual(Array.from({ length: MAX_SEGMENTS }, (_, k) => k))
  expect(screen.getByText(/30 minutes recorded/)).toBeTruthy()
})
