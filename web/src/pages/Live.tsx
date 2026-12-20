// The cook's phone while she cooks: records in self-contained segments, uploads them in order,
// and shows one question at a time while the dish is still on the stove.
import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api'
import AskRecordButton from '../components/AskRecordButton'
import { textIn } from '../lib/i18n'
import { audio, chime, hasVoice, pickMime, speak, useWakeLock } from '../lib/speech'
import type { LiveState, Question } from '../types'

// Each segment is its own recorder run, so every blob is a complete, decodable file.
const SEGMENT_MS = api.demo ? 8_000 : 45_000
const POLL_MS = 3_000
export const MAX_SEGMENTS = 40 // 30 minutes: what the server takes (live_routes.py); one more would be refused forever
const wait = (ms: number) => new Promise((r) => setTimeout(r, ms))

export default function Live() {
  const nav = useNavigate()
  const [consent, setConsent] = useState(false)
  const [id, setId] = useState<string | null>(null)
  const [stream, setStream] = useState<MediaStream | null>(null)
  const [error, setError] = useState('')
  const [uploaded, setUploaded] = useState(0)
  const [pending, setPending] = useState(0)
  const [state, setState] = useState<LiveState | null>(null)
  const [later, setLater] = useState<string[]>([])
  const [full, setFull] = useState(false) // 30 minutes recorded: nothing more is filmed
  const [finishing, setFinishing] = useState<'no' | 'confirm' | 'yes'>('no')
  const video = useRef<HTMLVideoElement>(null)
  const recording = useRef(false)
  const queue = useRef<{ index: number; blob: Blob }[]>([])
  const pumping = useRef<Promise<void> | null>(null)
  const lastSegment = useRef<Promise<void>>(Promise.resolve())
  const lastQ = useRef<string | null>(null)

  useWakeLock(!!stream)

  useEffect(() => { if (video.current && stream) video.current.srcObject = stream }, [stream])
  // Leaving the page stops the camera and the segment loop.
  // Two effects: one with [stream] would also clean up when the camera comes on, and end the loop after one piece.
  useEffect(() => () => { recording.current = false }, [])
  useEffect(() => () => { stream?.getTracks().forEach((t) => t.stop()) }, [stream])

  // Uploads go strictly in order; a failed one is retried with backoff while recording carries on.
  function pump(liveId: string) {
    pumping.current ??= (async () => {
      let delay = 2_000
      while (queue.current.length) {
        const { index, blob } = queue.current[0]
        try {
          await api.uploadSegment(liveId, index, blob)
          queue.current.shift()
          setUploaded((n) => n + 1)
          delay = 2_000
        } catch {
          await wait(delay)
          delay = Math.min(delay * 2, 30_000)
        }
        setPending(queue.current.length)
      }
      pumping.current = null
    })()
    return pumping.current
  }

  function record(liveId: string, s: MediaStream, index: number) {
    const mime = pickMime('video')
    const rec = new MediaRecorder(s, mime ? { mimeType: mime } : undefined)
    const chunks: Blob[] = []
    rec.ondataavailable = (e) => chunks.push(e.data)
    lastSegment.current = new Promise((done) => {
      rec.onstop = () => {
        queue.current.push({ index, blob: new Blob(chunks, { type: rec.mimeType }) })
        setPending(queue.current.length)
        void pump(liveId)
        if (recording.current && index + 1 < MAX_SEGMENTS) record(liveId, s, index + 1)
        else if (recording.current) { recording.current = false; setFull(true) }
        done()
      }
    })
    rec.start()
    const timer = setTimeout(() => rec.state === 'recording' && rec.stop(), SEGMENT_MS)
    stopNow.current = () => { clearTimeout(timer); if (rec.state === 'recording') rec.stop() }
  }
  const stopNow = useRef(() => {})

  async function begin() {
    audio() // unlock sound inside the tap so the question chime can play later
    setError('')
    try {
      const s = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: 'environment', width: { ideal: 1280 }, height: { ideal: 720 } }, audio: true,
      })
      const { id: liveId } = await api.startLive(consent).catch((e) => { s.getTracks().forEach((t) => t.stop()); throw e })
      setId(liveId)
      setStream(s)
      recording.current = true
      record(liveId, s, 0)
    } catch (e) {
      setError(e instanceof DOMException
        ? 'Camera or microphone is blocked. Allow both for this site, then try again.'
        : (e as Error).message)
    }
  }

  // Poll for the question to show now.
  useEffect(() => {
    if (!id) return
    const tick = async () => {
      const s = await api.getLive(id).catch(() => null)
      if (!s) return
      setState(s)
      if (s.question && s.question.id !== lastQ.current) {
        lastQ.current = s.question.id
        chime()
        // Read it out in the first language this phone has a voice for (often no Tamil voice).
        const lang = (['ta', 'hi', 'en'] as const).find((l) => hasVoice(l) && textIn(s.question!, l))
        if (lang) setTimeout(() => speak(textIn(s.question!, lang), lang), 900)
      }
    }
    void tick()
    const h = setInterval(tick, POLL_MS)
    return () => clearInterval(h)
  }, [id])

  async function answer(q: Question, a: { text?: string; audio?: Blob }) {
    await api.answerLive(id!, q.id, a)
    setState((s) => s && { ...s, question: null, answered: s.answered + 1 })
  }

  async function finish() {
    if (finishing === 'no') { setFinishing('confirm'); setTimeout(() => setFinishing((f) => f === 'confirm' ? 'no' : f), 4000); return }
    setFinishing('yes')
    recording.current = false
    stopNow.current()
    await lastSegment.current
    await pump(id!)
    stream?.getTracks().forEach((t) => t.stop())
    try { await api.finishLive(id!) } catch (e) { setError(`${(e as Error).message}. Tap to try again.`); return setFinishing('no') }
    nav(`/recipe/${id}`)
  }

  if (!id) {
    return (
      <main className="live-start">
        <h1>Cook live, answer as you go</h1>
        <p className="live-lede">
          Prop the phone where it can see the stove. It films in short pieces and asks you small questions
          while you cook, like “how much is konjam?”. Answer by voice, type, or tap Later.
        </p>
        <label className="consent">
          <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
          <span>I agree to record my cooking and voice so a recipe can be written from it.</span>
        </label>
        <button className="btn-primary btn-huge" disabled={!consent} onClick={begin}>
          Start camera
        </button>
        {error && <p className="error" role="alert">{error}</p>}
      </main>
    )
  }

  const q = state?.question && !later.includes(state.question.id) ? state.question : null

  return (
    <main className="live">
      <video ref={video} className="live-cam" autoPlay muted playsInline />
      <div className="live-status" aria-live="polite">
        {full ? <span className="live-demo">30 minutes recorded, the most I can take. Tap Finished cooking.</span>
          : <span className="live-rec"><span className="rec-dot" aria-hidden />Recording</span>}
        {api.demo && <span className="live-demo">Demo data</span>}
        <span>{uploaded} sent{pending > 0 && `, ${pending} waiting`}</span>
        <span>{state?.segmentsDone ?? 0} read</span>
        <span>{state?.answered ?? 0} answered</span>
      </div>

      {q && <LiveQuestion key={q.id} q={q} stream={stream!} onAnswer={(a) => answer(q, a)}
        onLater={() => { setLater((l) => [...l, q.id]); api.laterLive(id!, q.id).catch(() => {}) }} />}

      {error && <p className="error" role="alert">{error}</p>}
      <button className={`live-finish${finishing === 'confirm' ? ' is-confirm' : ''}`} onClick={finish}
        disabled={finishing === 'yes'}>
        {finishing === 'yes' ? 'Sending the last piece…' : finishing === 'confirm' ? 'Tap again to finish' : 'Finished cooking'}
      </button>
    </main>
  )
}

function LiveQuestion({ q, stream, onAnswer, onLater }: {
  q: Question; stream: MediaStream; onAnswer: (a: { text?: string; audio?: Blob }) => Promise<void>; onLater: () => void
}) {
  const [text, setText] = useState('')
  const [sending, setSending] = useState(false)
  const send = async (a: { text?: string; audio?: Blob }) => { setSending(true); await onAnswer(a).catch(() => setSending(false)) }

  return (
    <section className="live-q" role="dialog" aria-label="Question from the recipe writer">
      <p className="live-q-ta" lang="ta">{q.text_ta}</p>
      <p className="live-q-hi" lang="hi">{q.text_hi}</p>
      <p className="live-q-en">{q.text_en}</p>
      <AskRecordButton stream={stream} disabled={sending} onDone={(audio) => send({ audio })} />
      <form className="live-q-type" onSubmit={(e) => { e.preventDefault(); if (text.trim()) void send({ text }) }}>
        <input value={text} onChange={(e) => setText(e.target.value)} placeholder="Or type: 2 karandi" aria-label="Type the answer" />
        <button disabled={sending || !text.trim()}>Send</button>
      </form>
      <button className="live-q-later" onClick={onLater}>Later, after cooking</button>
    </section>
  )
}
