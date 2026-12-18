// "Watch Paati do this": the step's own part of the video (start..end), pausing at the end. The still frame is the poster.
import { useEffect, useImperativeHandle, useRef, useState, type Ref } from 'react'
import { playSegment } from '../lib/clip'

export interface ClipHandle { play(): void; pause(): void; playRange(from: number, to: number): void }

export function ClipPlayer({ src, start, end, poster, label, ref }: {
  src: string; start: number; end: number; poster?: string; label: string; ref?: Ref<ClipHandle>
}) {
  const video = useRef<HTMLVideoElement>(null)
  const stop = useRef(() => {})
  const [on, setOn] = useState(false) // native controls only once it plays, so they don't cover the button
  const playRange = (from: number, to: number) => { setOn(true); stop.current(); stop.current = playSegment(video.current!, from, to) }
  const play = () => playRange(start, end)
  useImperativeHandle(ref, () => ({ play, playRange, pause: () => video.current!.pause() }))
  useEffect(() => () => stop.current(), [])
  return (
    <div className="clip">
      {/* #t= shows the step's first frame when there is no picture, before anything loads */}
      <video ref={video} src={`${src}#t=${start}`} poster={poster} preload={poster ? 'none' : 'metadata'} playsInline controls={on}
        aria-label={label} />
      {!on && <button className="clip-play" onClick={play}>▶ {label}</button>}
    </div>
  )
}
