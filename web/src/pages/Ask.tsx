// Paati opens this from a WhatsApp link after cooking: one question, the clip it is about, one big button.
import { useEffect, useRef, useState } from 'react'
import { useParams } from 'react-router-dom'
import { api, type ApiError } from '../api'
import AskRecordButton from '../components/AskRecordButton'
import type { AskView } from '../types'

type Phase = 'loading' | 'ask' | 'sending' | 'thanks' | 'answered' | 'error'

export default function Ask() {
  const { token = '' } = useParams()
  const [view, setView] = useState<AskView | null>(null)
  const [phase, setPhase] = useState<Phase>('loading')
  const [typing, setTyping] = useState(false)
  const [text, setText] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    api.getAsk(token).then((v) => { setView(v); setPhase(v.question.status === 'answered' || v.question.status === 'skipped' ? 'answered' : 'ask') })
      .catch((e: Error) => { setError(e.message); setPhase((e as ApiError).status === 409 ? 'answered' : 'error') })
  }, [token])

  async function send(a: { text?: string; audio?: Blob }) {
    setError('')
    setPhase('sending')
    try {
      await api.answerAsk(token, a)
      setPhase('thanks')
    } catch (e) {
      const msg = (e as Error).message
      if ((e as ApiError).status === 409) setPhase('answered')
      else { setError(`Not sent: ${msg}. Please try once more.`); setPhase('ask') }
    }
  }

  if (phase === 'loading') return <main className="ask"><p className="ask-wait">Opening the question…</p></main>
  if (phase === 'thanks' || phase === 'answered') {
    return (
      <main className="ask ask-done">
        <p className="ask-done-ta" lang="ta">{phase === 'thanks' ? 'நன்றி பாட்டி!' : 'ஏற்கனவே பதில் சொல்லிவிட்டீர்கள்'}</p>
        <h1>{phase === 'thanks' ? 'Thank you Paati!' : 'This one is already answered'}</h1>
        <p>{phase === 'thanks'
          ? 'Your answer goes straight into the recipe for the grandchildren.'
          : 'Someone already answered this question, or the link is too old. Nothing more to do here.'}</p>
      </main>
    )
  }
  if (phase === 'error' || !view) {
    return <main className="ask"><h1>This link didn't open</h1><p className="error">{error}</p></main>
  }

  const q = view.question
  return (
    <main className="ask">
      <p className="ask-dish">{view.recipeTitle}</p>
      {view.clipUrl && <AskClip url={view.clipUrl} start={view.start_s} end={view.end_s} />}
      <p className="ask-q-ta" lang="ta">{q.text_ta}</p>
      <p className="ask-q-en">{q.text_en}</p>
      <AskRecordButton disabled={phase === 'sending'} onDone={(audio) => send({ audio })} />
      {typing ? (
        <form className="ask-type" onSubmit={(e) => { e.preventDefault(); if (text.trim()) void send({ text }) }}>
          <textarea value={text} onChange={(e) => setText(e.target.value)} rows={2} autoFocus aria-label="Your answer" />
          <button className="btn-primary" disabled={phase === 'sending' || !text.trim()}>Send answer</button>
        </form>
      ) : (
        <button className="ask-type-toggle" onClick={() => setTyping(true)}>Type instead</button>
      )}
      {phase === 'sending' && <p className="ask-wait">Sending…</p>}
      {error && <p className="error" role="alert">{error}</p>}
    </main>
  )
}

/** The moment in her video this question is about, looping, muted. */
function AskClip({ url, start, end }: { url: string; start: number; end: number }) {
  const ref = useRef<HTMLVideoElement>(null)
  const [broken, setBroken] = useState(false)
  if (broken) return null
  return (
    <video ref={ref} className="ask-clip" src={`${url}#t=${start},${end}`} autoPlay muted playsInline
      onError={() => setBroken(true)}
      onTimeUpdate={() => { const v = ref.current!; if (v.currentTime >= end || v.currentTime < start) v.currentTime = start }}
      onPause={() => { const v = ref.current!; if (v.currentTime >= end) { v.currentTime = start; void v.play() } }} />
  )
}
