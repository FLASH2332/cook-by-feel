import { useRef, useState } from 'react'
import type { Lang } from '../types'

// Minimal Web Speech API hook (Chrome, Edge, Safari). Returns null when the browser has no recognition.
type Rec = { lang: string; interimResults: boolean; start(): void; stop(): void;
  onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null; onend: (() => void) | null }
const Ctor = (window as unknown as { SpeechRecognition?: new () => Rec; webkitSpeechRecognition?: new () => Rec })
const SR = Ctor.SpeechRecognition ?? Ctor.webkitSpeechRecognition
const LOCALE: Record<Lang, string> = { en: 'en-IN', hi: 'hi-IN', ta: 'ta-IN' }

export function useSpeech(lang: Lang, onText: (t: string) => void) {
  const [listening, setListening] = useState(false)
  const rec = useRef<Rec | null>(null)
  if (!SR) return null
  const toggle = () => {
    if (listening) return rec.current?.stop()
    const r = new SR()
    r.lang = LOCALE[lang]
    r.interimResults = false
    r.onresult = (e) => onText(Array.from(e.results).map((x) => x[0].transcript).join(' '))
    r.onend = () => setListening(false)
    rec.current = r
    r.start()
    setListening(true)
  }
  return { listening, toggle }
}
