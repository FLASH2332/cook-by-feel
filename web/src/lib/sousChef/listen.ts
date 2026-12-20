// Browser speech recognition for the sous-chef: always-on while the toggle is on (restarts when the browser ends
// a session), or one phrase for push-to-talk. It keeps listening while the phone speaks: each phrase says what was
// sounding while it was heard (the phone's voice, or a video clip; recognisers deliver the final text up to a second
// or two late, so just after counts too), and the agent takes the phone's own words out of it (voice.ts own).
import { useEffect, useRef, useState } from 'react'
import type { Lang } from '../../types'

interface Rec { lang: string; continuous: boolean; interimResults: boolean; start(): void; stop(): void; abort(): void
  onresult: ((e: { resultIndex: number; results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal: boolean }> }) => void) | null
  onend: (() => void) | null; onerror: ((e: { error: string }) => void) | null }
const SR = window as unknown as { SpeechRecognition?: new () => Rec; webkitSpeechRecognition?: new () => Rec }
export const Recognition = SR.SpeechRecognition ?? SR.webkitSpeechRecognition
const LOCALE: Record<Lang, string> = { en: 'en-IN', hi: 'hi-IN', ta: 'ta-IN' }
const playing = (tag: string) => [...document.querySelectorAll(tag)].some((m) => !(m as HTMLMediaElement).paused && !(m as HTMLMediaElement).muted)
/** The phone's own voice: browser speech or a step's recorded audio. Its words are known, unlike a clip's. */
export const speaking = () => ('speechSynthesis' in window && speechSynthesis.speaking) || playing('audio')
/** What was sounding while a phrase was heard. */
export type Over = 'voice' | 'clip' | null

export const ECHO_TAIL_MS = 1500
const last = { voice: -Infinity, clip: -Infinity }
/** Notes when the phone last spoke or played a clip, while a recogniser is on; returns the stop function. */
const watchSpeech = () => {
  const h = setInterval(() => { if (speaking()) last.voice = Date.now(); if (playing('video')) last.clip = Date.now() }, 200)
  return () => clearInterval(h)
}
const sounding = (): Over => Date.now() - last.clip < ECHO_TAIL_MS ? 'clip' : speaking() || Date.now() - last.voice < ECHO_TAIL_MS ? 'voice' : null

export interface Heard { onFinal(text: string, over: Over): void; onPartial?(text: string, over: Over): void; onDenied?(): void }

function recogniser(lang: Lang, continuous: boolean, heard: Heard, onHearing: (h: boolean) => void): Rec {
  const r = new Recognition!()
  r.lang = LOCALE[lang]
  r.continuous = continuous
  r.interimResults = true
  let over: Over = null // strongest thing that sounded during this phrase: a clip, else the voice
  r.onresult = (e) => {
    for (let k = e.resultIndex; k < e.results.length; k++) {
      const res = e.results[k]
      onHearing(!res.isFinal)
      const now = sounding()
      over = over === 'clip' || now === 'clip' ? 'clip' : over ?? now
      if (res.isFinal) { heard.onFinal(res[0].transcript, over); over = null }
      else heard.onPartial?.(res[0].transcript, over)
    }
  }
  return r
}

/** Always listening while `on`; returns [active, hearing-someone-now]. */
export function useListening(on: boolean, lang: Lang, heard: Heard): [boolean, boolean] {
  const [active, setActive] = useState(false)
  const [hearing, setHearing] = useState(false)
  const handler = useRef(heard)
  useEffect(() => { handler.current = heard })
  useEffect(() => {
    if (!on || !Recognition) return
    let live = true
    const r = recogniser(lang, true, { onFinal: (t, o) => handler.current.onFinal(t, o), onPartial: (t, o) => handler.current.onPartial?.(t, o) }, setHearing), unwatch = watchSpeech()
    r.onerror = (e) => { if (e.error === 'not-allowed' || e.error === 'service-not-allowed') { live = false; handler.current.onDenied?.() } }
    r.onend = () => { if (live) r.start(); else setActive(false) }
    r.start()
    setActive(true)
    return () => { live = false; r.abort(); unwatch(); setActive(false); setHearing(false) }
  }, [on, lang])
  return [active, hearing]
}

/** Push-to-talk: listen for one phrase; call the returned function to stop early. */
export function listenOnce(lang: Lang, onFinal: (text: string) => void, onEnd: () => void): () => void {
  const r = recogniser(lang, false, { onFinal }, () => {}), unwatch = watchSpeech()
  r.onend = () => { unwatch(); onEnd() }
  r.onerror = () => { unwatch(); onEnd() }
  r.start()
  return () => r.stop()
}
