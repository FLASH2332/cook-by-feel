import { describe, expect, it } from 'vitest'
import { clock, pause, remaining, reset, resume, timerLeft, type Timer } from './timers'

describe('remaining', () => {
  it('counts down from the wall clock', () => {
    expect(remaining(0, 5, 0)).toBe(300)
    expect(remaining(1000, 1, 31_500)).toBe(29)
  })
  it('jumps correctly after a long sleep and never goes below zero', () => {
    expect(remaining(0, 10, 9 * 60_000)).toBe(60)
    expect(remaining(0, 1, 10 * 60_000)).toBe(0)
  })
})

describe('pause and resume', () => {
  const t: Timer = { id: 'a', label: 'x', durationMin: 2, startedAt: 0, pausedAt: null, alerted: false }
  it('freezes while paused and continues after', () => {
    const p = pause(t, 30_000)
    expect(timerLeft(p, 90_000)).toBe(90)
    const r = resume(p, 90_000)
    expect(timerLeft(r, 100_000)).toBe(80)
  })
  it('reset starts paused at full length', () => {
    expect(timerLeft(reset(t, 50_000), 70_000)).toBe(120)
  })
  it('formats m:ss', () => expect(clock(65)).toBe('1:05'))
})
