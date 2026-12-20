// Browser sound and media helpers shared by Live, Ask and Cook: beeps, speech, wake lock, recording.
import { useEffect } from 'react'
import type { Lang } from '../types'

let ctx: AudioContext | null = null
/** Call from a tap first: iOS only lets audio start inside a user gesture. */
export function audio(): AudioContext {
  ctx ??= new AudioContext()
  if (ctx.state === 'suspended') void ctx.resume()
  return ctx
}

function tone(freq: number, at: number, len: number, vol = 0.3) {
  const c = audio(), o = c.createOscillator(), g = c.createGain()
  o.frequency.value = freq
  g.gain.setValueAtTime(0, c.currentTime + at)
  g.gain.linearRampToValueAtTime(vol, c.currentTime + at + 0.02)
  g.gain.exponentialRampToValueAtTime(0.001, c.currentTime + at + len)
  o.connect(g).connect(c.destination)
  o.start(c.currentTime + at)
  o.stop(c.currentTime + at + len + 0.05)
}

/** Soft two-note chime: a new question for the cook. */
export const chime = () => { tone(660, 0, 0.5, 0.2); tone(990, 0.18, 0.7, 0.2) }
/** Loud repeated beep: a timer reached zero. */
export const beep = (times = 4) => { for (let i = 0; i < times; i++) tone(880, i * 0.45, 0.3, 0.5) }

const VOICE: Record<Lang, string> = { en: 'en-IN', hi: 'hi-IN', ta: 'ta-IN' }

/** The last thing said or read aloud, so the sous-chef can tell its own voice from the cook's. */
export const spoken = { text: '' }

/** Speak with the browser voice. Returns false when there is no speech synthesis at all. */
export function speak(text: string, lang: Lang): boolean {
  if (!('speechSynthesis' in window)) return false
  const u = new SpeechSynthesisUtterance(text)
  u.lang = VOICE[lang]
  u.voice = speechSynthesis.getVoices().find((v) => v.lang.replace('_', '-') === VOICE[lang]) ?? null
  speechSynthesis.cancel()
  spoken.text = text
  speechSynthesis.speak(u)
  return true
}
export const hasVoice = (lang: Lang) =>
  'speechSynthesis' in window && speechSynthesis.getVoices().some((v) => v.lang.replace('_', '-') === VOICE[lang])

/** Keep the screen on while `on`; re-acquired when the tab comes back (the browser drops it when hidden). */
export function useWakeLock(on: boolean) {
  useEffect(() => {
    if (!on || !('wakeLock' in navigator)) return
    let lock: WakeLockSentinel | null = null
    const get = () => { navigator.wakeLock.request('screen').then((l) => { lock = l }).catch(() => {}) }
    const vis = () => { if (document.visibilityState === 'visible') get() }
    get()
    document.addEventListener('visibilitychange', vis)
    return () => { document.removeEventListener('visibilitychange', vis); void lock?.release() }
  }, [on])
}

/** A container MediaRecorder supports: webm (VP8/Opus) where it can, mp4 on Safari. */
export function pickMime(kind: 'video' | 'audio'): string {
  const options = kind === 'video'
    ? ['video/webm;codecs=vp8,opus', 'video/webm', 'video/mp4']
    : ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4']
  return options.find((m) => MediaRecorder.isTypeSupported(m)) ?? ''
}
