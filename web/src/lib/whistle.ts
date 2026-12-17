// Pressure-cooker whistle detection (experimental). A whistle is a loud, sustained hiss whose energy
// sits in roughly 2–5 kHz and stands well above the low band where speech and clatter live.
// Same idea as amplitude/band whistle counters (e.g. CookerWhistleCounter, cookoo), kept pure here.

export interface Frame { t: number; band: number; low: number } // ms, mean dB in 2–5 kHz, mean dB in 100–1000 Hz

export interface WhistleOpts {
  minDb: number        // band level needed to count as loud
  minRatioDb: number   // band must beat the low band by this much
  minMs: number        // must stay loud this long
  refractoryMs: number // ignore new whistles for this long after one is counted
}

export const DEFAULTS: WhistleOpts = { minDb: -55, minRatioDb: 6, minMs: 800, refractoryMs: 4000 }

export interface DetectorState { loudSince: number | null; counted: boolean; lastAt: number }
export const initial = (): DetectorState => ({ loudSince: null, counted: false, lastAt: -Infinity })

/** Feed one frame; returns the new state and whether a whistle was completed on this frame. */
export function step(s: DetectorState, f: Frame, o: WhistleOpts = DEFAULTS): [DetectorState, boolean] {
  const loud = f.band >= o.minDb && f.band - f.low >= o.minRatioDb
  if (!loud) return [{ ...s, loudSince: null, counted: false }, false]
  const since = s.loudSince ?? f.t
  if (!s.counted && f.t - since >= o.minMs && f.t - s.lastAt >= o.refractoryMs)
    return [{ loudSince: since, counted: true, lastAt: f.t }, true]
  return [{ ...s, loudSince: since }, false]
}

export function countWhistles(frames: Frame[], o: WhistleOpts = DEFAULTS): number {
  let s = initial(), n = 0
  for (const f of frames) { const [next, hit] = step(s, f, o); s = next; if (hit) n++ }
  return n
}

/** Mean dB of analyser bins between lo and hi Hz (from getFloatFrequencyData). */
export function bandDb(db: Float32Array, sampleRate: number, lo: number, hi: number): number {
  const hz = sampleRate / 2 / db.length
  const a = Math.floor(lo / hz), b = Math.min(db.length - 1, Math.ceil(hi / hz))
  let sum = 0
  for (let i = a; i <= b; i++) sum += db[i]
  return sum / (b - a + 1)
}
