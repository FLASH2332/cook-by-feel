import { describe, expect, it, vi } from 'vitest'
import { playSegment } from './clip'

function fakeVideo() {
  const v = document.createElement('video')
  v.play = vi.fn(() => Promise.resolve())
  v.pause = vi.fn()
  return v
}
const at = (v: HTMLVideoElement, t: number, ev = 'timeupdate') => { v.currentTime = t; v.dispatchEvent(new Event(ev)) }

describe('playSegment', () => {
  it('seeks to start and plays', () => {
    const v = fakeVideo()
    playSegment(v, 30, 70)
    expect(v.currentTime).toBe(30)
    expect(v.play).toHaveBeenCalled()
  })

  it('pauses at the end when not looping', () => {
    const v = fakeVideo()
    playSegment(v, 30, 70)
    at(v, 50)
    expect(v.pause).not.toHaveBeenCalled()
    at(v, 70.2)
    expect(v.pause).toHaveBeenCalledTimes(1)
  })

  it('seeks back to start when looping', () => {
    const v = fakeVideo()
    playSegment(v, 30, 70, true)
    at(v, 71)
    expect(v.currentTime).toBe(30)
    expect(v.pause).not.toHaveBeenCalled()
  })

  it('cleanup pauses and stops watching the segment', () => {
    const v = fakeVideo()
    const stop = playSegment(v, 30, 70, true)
    stop()
    expect(v.pause).toHaveBeenCalledTimes(1)
    at(v, 90)
    expect(v.currentTime).toBe(90)
  })

  it('a manual seek outside the segment releases control', () => {
    const v = fakeVideo()
    playSegment(v, 30, 70, true)
    at(v, 150, 'seeking')
    at(v, 151)
    expect(v.currentTime).toBe(151)
  })
})
