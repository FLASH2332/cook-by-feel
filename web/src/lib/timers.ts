// Wall-clock timers: state is timestamps, never a ticking counter, so a locked phone or a
// throttled background tab can't make a timer drift. The UI just re-reads the clock.

/** Seconds left (whole, never below 0) for a timer started at `startedAtMs` lasting `durationMin`. */
export function remaining(startedAtMs: number, durationMin: number, nowMs: number): number {
  return Math.max(0, Math.floor((startedAtMs + durationMin * 60_000 - nowMs) / 1000))
}

export interface Timer {
  id: string
  label: string
  durationMin: number
  startedAt: number
  pausedAt: number | null // set while paused; resuming shifts startedAt by the pause length
  alerted: boolean
}

export const timerLeft = (t: Timer, now: number) => remaining(t.startedAt, t.durationMin, t.pausedAt ?? now)

export const pause = <T extends Timer>(t: T, now: number): T => (t.pausedAt ? t : { ...t, pausedAt: now })
export const resume = <T extends Timer>(t: T, now: number): T =>
  t.pausedAt ? { ...t, startedAt: t.startedAt + (now - t.pausedAt), pausedAt: null } : t
export const reset = <T extends Timer>(t: T, now: number): T => ({ ...t, startedAt: now, pausedAt: now, alerted: false })

export const clock = (s: number) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
