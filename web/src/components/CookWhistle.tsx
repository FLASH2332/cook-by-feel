// Whistle counter for pressure-cooker steps: a big +1, and an experimental "listen" mode on the mic.
import { useEffect, useRef, useState } from 'react'
import { t } from '../lib/i18n'
import { audio, beep, speak } from '../lib/speech'
import { bandDb, initial, step } from '../lib/whistle'
import type { Lang } from '../types'

export default function CookWhistle({ target, lang }: { target: number; lang: Lang }) {
  const [count, setCount] = useState(0)
  const [listening, setListening] = useState(false)
  const [error, setError] = useState('')
  const stop = useRef(() => {})

  useEffect(() => {
    if (count > 0 && count === target) {
      beep(4)
      navigator.vibrate?.([400, 200, 400])
      speak(`${target} ${t(lang, 'whistles')}. ${t(lang, 'timeUp')}`, lang)
    }
  }, [count, target, lang])

  useEffect(() => () => stop.current(), [])

  async function listen() {
    if (listening) { stop.current(); setListening(false); return }
    try {
      // Raw mic: the browser's speech clean-up would treat the whistle hiss as noise and remove it.
      const mic = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false },
      })
      const c = audio(), src = c.createMediaStreamSource(mic), an = c.createAnalyser()
      an.fftSize = 2048
      an.smoothingTimeConstant = 0.2
      src.connect(an)
      const buf = new Float32Array(an.frequencyBinCount)
      let s = initial()
      // setInterval, not requestAnimationFrame: rAF stops entirely when the screen is off.
      const h = setInterval(() => {
        an.getFloatFrequencyData(buf)
        const [next, hit] = step(s, { t: performance.now(), band: bandDb(buf, c.sampleRate, 2000, 5000), low: bandDb(buf, c.sampleRate, 100, 1000) })
        s = next
        if (hit) { setCount((n) => n + 1); beep(1) }
      }, 50)
      stop.current = () => { clearInterval(h); src.disconnect(); mic.getTracks().forEach((tr) => tr.stop()) }
      setListening(true)
      setError('')
    } catch {
      setError('Microphone is blocked, so count by tapping.')
    }
  }

  return (
    <div className="whistle">
      <button className="whistle-tap" onClick={() => setCount((n) => n + 1)} aria-label={`${t(lang, 'whistles')} +1`}>
        <span className="whistle-count">{count}<small>/{target}</small></span>
        <span>{t(lang, 'whistles')} +1</span>
      </button>
      <div className="whistle-side">
        <button className={`chip-btn${listening ? ' is-on' : ''}`} aria-pressed={listening} onClick={listen}>
          {listening ? '● ' : ''}{t(lang, 'listen')}
        </button>
        <small>{t(lang, 'experimental')}</small>
        <button className="chip-btn" onClick={() => setCount(0)} disabled={!count}>{t(lang, 'reset')}</button>
        {error && <small className="error">{error}</small>}
      </div>
    </div>
  )
}
