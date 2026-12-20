// One big voice-answer button for the cook. Tap to start, tap again to stop; or hold and let go.
// Used by Live (shares the camera's mic track) and Ask (asks for the mic itself).
import { useRef, useState } from 'react'
import { pickMime } from '../lib/speech'

interface Props { stream?: MediaStream; onDone: (audio: Blob) => void; disabled?: boolean }

export default function AskRecordButton({ stream, onDone, disabled }: Props) {
  const rec = useRef<MediaRecorder | null>(null)
  const press = useRef({ at: 0, wasOn: false })
  const [on, setOn] = useState(false)
  const [error, setError] = useState('')

  async function start() {
    try {
      const mic = stream ? new MediaStream(stream.getAudioTracks())
        : await navigator.mediaDevices.getUserMedia({ audio: true })
      const mime = pickMime('audio')
      const r = new MediaRecorder(mic, mime ? { mimeType: mime } : undefined)
      const chunks: Blob[] = []
      r.ondataavailable = (e) => chunks.push(e.data)
      r.onstop = () => {
        if (!stream) mic.getTracks().forEach((t) => t.stop())
        onDone(new Blob(chunks, { type: r.mimeType }))
      }
      r.start()
      rec.current = r
      setOn(true)
      setError('')
    } catch {
      setError('Microphone is blocked. Allow it in the browser, or type the answer.')
    }
  }

  function stop() { rec.current?.stop(); rec.current = null; setOn(false) }

  return (
    <div className="rec-wrap">
      <button
        type="button"
        className={`rec-btn${on ? ' is-on' : ''}`}
        disabled={disabled}
        aria-pressed={on}
        onPointerDown={() => { press.current = { at: Date.now(), wasOn: on }; if (!on) void start() }}
        // Second tap stops; a long first press is hold-to-talk, so letting go stops too.
        onPointerUp={() => { if (press.current.wasOn || Date.now() - press.current.at > 600) stop() }}
      >
        <span className="rec-dot" aria-hidden />
        {on ? 'Listening… tap to send' : 'Tap to answer'}
      </button>
      {error && <p className="rec-error" role="alert">{error}</p>}
    </div>
  )
}
