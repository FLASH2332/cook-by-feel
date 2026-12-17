import { describe, expect, it } from 'vitest'
import { bandDb, countWhistles, type Frame } from './whistle'

// 50 ms frames: `ms` of sound with given band/low levels.
const run = (start: number, ms: number, band: number, low: number): Frame[] =>
  Array.from({ length: ms / 50 }, (_, i) => ({ t: start + i * 50, band, low }))
const quiet = (start: number, ms: number) => run(start, ms, -90, -80)
const whistle = (start: number, ms: number) => run(start, ms, -30, -50)

describe('countWhistles', () => {
  it('counts sustained high-band hiss once each', () => {
    expect(countWhistles([...quiet(0, 1000), ...whistle(1000, 2000), ...quiet(3000, 5000), ...whistle(8000, 1500)])).toBe(2)
  })
  it('ignores short bursts (a spoon on a vessel)', () => {
    expect(countWhistles([...whistle(0, 500), ...quiet(500, 500), ...whistle(1000, 400)])).toBe(0)
  })
  it('ignores loud speech dominated by the low band', () => {
    expect(countWhistles(run(0, 3000, -35, -25))).toBe(0)
  })
  it('does not double count a whistle that flickers within the refractory period', () => {
    expect(countWhistles([...whistle(0, 1200), ...quiet(1200, 100), ...whistle(1300, 1200)])).toBe(1)
  })
})

describe('bandDb', () => {
  it('averages the bins in the band', () => {
    const db = new Float32Array(1024).fill(-100) // 24 kHz over 1024 bins, ~23.4 Hz each
    for (let i = 85; i <= 214; i++) db[i] = -20 // ~2–5 kHz
    expect(bandDb(db, 48000, 2000, 5000)).toBeGreaterThan(-22)
    expect(bandDb(db, 48000, 100, 1000)).toBe(-100)
  })
})
