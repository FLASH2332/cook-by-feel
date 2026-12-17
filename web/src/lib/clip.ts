// Play one segment of a video: seek to start, play, and when playback passes end either loop or pause.
// Returns a cleanup that stops controlling the video (and pauses it). A manual seek outside the segment
// hands control back to the user.
export function playSegment(video: HTMLVideoElement, start: number, end: number, loop = false): () => void {
  const onTime = () => {
    if (video.currentTime < end) return
    if (loop) video.currentTime = start
    else { video.pause(); stop() }
  }
  const onSeeking = () => {
    if (video.currentTime < start - 0.5 || video.currentTime > end + 0.5) stop()
  }
  const stop = () => {
    video.removeEventListener('timeupdate', onTime)
    video.removeEventListener('seeking', onSeeking)
  }
  video.currentTime = start
  video.addEventListener('timeupdate', onTime)
  video.addEventListener('seeking', onSeeking)
  video.play().catch(() => {}) // autoplay refusal leaves the video seeked and paused
  return () => { stop(); video.pause() }
}
