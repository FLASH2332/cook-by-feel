// The evidence for the selected step or ingredient: the clip (the page's video, above), Paati's words with the match
// check, the still frame, text seen on screen, and how sure we are.
import { SOURCE_LABEL, clock } from './format'
import { AiLabel } from './AiLabel'
import { Uncertain } from './Uncertain'
import { useProof } from '../lib/useProof'
import type { Lang } from '../types'

export function ProofPane({ lang, seek, replay }: { lang: Lang; seek: (t: number) => void; replay: (a: number, b: number) => void }) {
  const p = useProof()?.proof
  if (!p) return <div className="proof-card proof-empty"><p className="muted">Tap a step or an ingredient to see the proof here: the clip, her words, the frame.</p></div>
  const pct = p.confidence === null ? null : Math.round(p.confidence * 100)
  return (
    <div className="proof-card" aria-live="polite">
      <h3>{p.title}{p.start_s !== null && <button className="link-btn" onClick={() => replay(p.start_s!, p.end_s!)}>▶ {clock(p.start_s)}–{clock(p.end_s!)}</button>}</h3>
      {p.quote
        ? <blockquote className="proof-quote" lang="ta"><mark>“{p.quote}”</mark>
          {p.quote_check === 'verified' && <span className="chip chip-leaf">✓ found in the transcript</span>}
          {p.quote_check === 'unverified' && <span className="chip chip-plain flag">not found in the transcript</span>}</blockquote>
        : <p className="muted">No quote: nothing she said is attached to this.</p>}
      <p className="proof-facts">
        {p.frame_s !== null && <button className="chip chip-plain" onClick={() => seek(p.frame_s!)}>🎞 {p.kind === 'ingredient' ? 'seen' : 'starts'} at {clock(p.frame_s)}</button>}
        {p.source && <span className="chip chip-plain">{SOURCE_LABEL[p.source]}{pct !== null && <span className="meter" aria-label={`confidence ${pct}%`}><i style={{ width: `${pct}%` }} /></span>}</span>}
        {pct !== null && <span className="muted">{pct}% sure</span>}
      </p>
      {p.imageUrl && <figure className="proof-frame"><img src={p.imageUrl} alt="" width={240} height={135} /><AiLabel kind="frame" lang={lang} /></figure>}
      {p.screen.length > 0 && <p className="proof-screen">On screen: {p.screen.map((t) => <button key={t.t_s} className="chip" onClick={() => seek(t.t_s)}>{t.text} · {clock(t.t_s)}</button>)}</p>}
      <Uncertain items={p.uncertain} lang={lang} />
    </div>
  )
}
