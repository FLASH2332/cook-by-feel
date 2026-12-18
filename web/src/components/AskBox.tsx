import { useState } from 'react'
import { api } from '../api'
import type { ChatAnswer, Lang, Step } from '../types'
import { clock, stepText } from './format'
import { AiLabel } from './AiLabel'
import { useSpeech } from './useSpeech'

// Follower questions about the recipe, answered from the video with citations that play the clip.
export function AskBox({ recipeId, steps, lang, play }:
  { recipeId: string; steps: Step[]; lang: Lang; play: (start: number, end: number) => void }) {
  const [text, setText] = useState('')
  const [stepId, setStepId] = useState('')
  const [answer, setAnswer] = useState<ChatAnswer | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const mic = useSpeech(lang, setText)

  async function ask(e: React.FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try { setAnswer(await api.chat(recipeId, text, stepId || null, lang)) }
    catch (err) { setError((err as Error).message) }
    finally { setBusy(false) }
  }

  return (
    <section className="askbox">
      <h2>Ask about this recipe</h2>
      <form onSubmit={ask}>
        <div className="ask-row">
          <input value={text} onChange={(e) => setText(e.target.value)} placeholder="Can I use brown sugar instead?"
            aria-label="Your question" lang={lang} required />
          {mic && (
            <button type="button" className={`btn btn-quiet mic ${mic.listening ? 'mic-on' : ''}`} onClick={mic.toggle}
              aria-label={mic.listening ? 'Stop listening' : 'Speak your question'}>🎤</button>
          )}
        </div>
        <div className="ask-row">
          <select value={stepId} onChange={(e) => setStepId(e.target.value)} aria-label="About which step">
            <option value="">Any step</option>
            {steps.map((s, n) => <option key={s.id} value={s.id}>Step {n + 1}: {stepText(s, 'en').slice(0, 40)}</option>)}
          </select>
          <button className="btn" disabled={busy || !text.trim()}>{busy ? 'Asking…' : 'Ask'}</button>
        </div>
      </form>
      {error && <p className="error" role="alert">{error}</p>}
      {answer && (
        <div className="answer" aria-live="polite">
          <p>{answer.answer} <AiLabel kind="chat" lang={lang} /></p>
          <p className="step-meta">
            {answer.citations.map((c) => (
              <button key={c.start_s} className="chip cite" onClick={() => play(c.start_s, c.end_s)}>
                ▶ {clock(c.start_s)}–{clock(c.end_s)} in the video
              </button>
            ))}
          </p>
          {answer.safety.map((w) => <p key={w} className="safety">⚠ {w}</p>)}
        </div>
      )}
    </section>
  )
}
