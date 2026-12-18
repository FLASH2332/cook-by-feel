// Browser speech recognition for the sous-chef: always-on while the toggle is on (restarts when the browser ends
// a session), or one phrase for push-to-talk. Results heard while the phone itself is speaking are dropped, so
// the sous-chef doesn't answer its own voice.
import { useEffect, useRef, useState } from 'react'
import type { Lang } from '../../types'

interface Rec { lang: string; continuous: boolean; interimResults: boolean; start(): void; stop(): void; abort(): void
  onresult: ((e: { resultIndex: number; results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal: boolean }> }) => void) | null
  onend: (() => void) | null; onerror: ((e: { error: string }) => void) | null }
const SR = window as unknown as { SpeechRecognition?: new () => Rec; webkitSpeechRecognition?: new () => Rec }
export const Recognition = SR.SpeechRecognition ?? SR.webkitSpeechRecognition
const LOCALE: Record<Lang, string> = { en: 'en-IN', hi: 'hi-IN', ta: 'ta-IN' }
// The phone's own voice: browser speech, or any playing <audio>/<video> with sound (Polly step audio, Paati's clip).
const speaking = () => ('speechSynthesis' in window && speechSynthesis.speaking)
  || [...document.querySelectorAll('audio, video')].some((m) => !(m as HTMLMediaElement).paused && !(m as HTMLMediaElement).muted)

function recogniser(lang: Lang, continuous: boolean, onFinal: (text: string) => void, onHearing: (h: boolean) => void): Rec {
  const r = new Recognition!()
  r.lang = LOCALE[lang]
  r.continuous = continuous
  r.interimResults = true
  r.onresult = (e) => {
    for (let k = e.resultIndex; k < e.results.length; k++) {
      const res = e.results[k]
      onHearing(!res.isFinal)
      if (res.isFinal && !speaking()) onFinal(res[0].transcript)
    }
  }
  return r
}

/** Always listening while `on`; returns [active, hearing-someone-now]. */
export function useListening(on: boolean, lang: Lang, onFinal: (text: string) => void): [boolean, boolean] {
  const [active, setActive] = useState(false)
  const [hearing, setHearing] = useState(false)
  const handler = useRef(onFinal)
  useEffect(() => { handler.current = onFinal })
  useEffect(() => {
    if (!on || !Recognition) return
    let live = true
    const r = recogniser(lang, true, (t) => handler.current(t), setHearing)
    r.onerror = (e) => { if (e.error === 'not-allowed' || e.error === 'service-not-allowed') live = false }
    r.onend = () => { if (live) r.start(); else setActive(false) }
    r.start()
    setActive(true)
    return () => { live = false; r.abort(); setActive(false); setHearing(false) }
  }, [on, lang])
  return [active, hearing]
}

/** Push-to-talk: listen for one phrase; call the returned function to stop early. */
export function listenOnce(lang: Lang, onFinal: (text: string) => void, onEnd: () => void): () => void {
  const r = recogniser(lang, false, onFinal, () => {})
  r.onend = onEnd
  r.onerror = () => onEnd()
  r.start()
  return () => r.stop()
}
