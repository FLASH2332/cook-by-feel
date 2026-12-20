// Pictures (Wikimedia Commons) and YouTube videos for "what does it look like / how is it done". Used on the Recipe page
// and in the cook-along's "How do I do this?" sheet. A video plays only after a tap, through youtube-nocookie.
import { useEffect, useState } from 'react'
import { api } from '../api'
import { videosFor, type VideoResult } from '../services/agentTools'
import type { Lang, Reference } from '../types'
import { AiLabel } from './AiLabel'
import './Looks.css'

export type Kind = 'ingredient' | 'utensil'
const YT_ID = /^[A-Za-z0-9_-]{11}$/
const L = {
  playing: ['Play video', 'वीडियो चलाएँ', 'வீடியோவை இயக்கு'],
  search: ['Search YouTube', 'YouTube पर खोजें', 'YouTube-இல் தேடு'],
  none: ['No pictures found.', 'कोई तस्वीर नहीं मिली।', 'படங்கள் இல்லை.'],
  looking: ['Looking…', 'खोज रहे हैं…', 'தேடுகிறேன்…'],
  videos: ['Videos', 'वीडियो', 'வீடியோக்கள்'],
  pictures: ['Pictures', 'तस्वीरें', 'படங்கள்'],
  note: ["Pictures and videos come from the web to show the technique; they are not from this recipe's video.",
    'तस्वीरें और वीडियो वेब से हैं, इस रेसिपी के वीडियो से नहीं।', 'படங்களும் வீடியோக்களும் இணையத்திலிருந்து; இந்த சமையலின் வீடியோவிலிருந்து அல்ல.'],
} satisfies Record<string, [string, string, string]>
export const word = (lang: Lang, k: keyof typeof L) => L[k][{ en: 0, hi: 1, ta: 2 }[lang]]

export function YouTubeEmbed({ id, title, lang = 'en' }: { id: string; title: string; lang?: Lang }) {
  const [on, setOn] = useState(false)
  if (!YT_ID.test(id)) return null
  return on
    ? <iframe className="yt" src={`https://www.youtube-nocookie.com/embed/${id}?autoplay=1`} title={title} loading="lazy"
        allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowFullScreen referrerPolicy="strict-origin-when-cross-origin" />
    : <button className="yt-play" onClick={() => setOn(true)}>▶ {word(lang, 'playing')}: {title}</button>
}

export function Pictures({ refs, lang = 'en' }: { refs: Reference[]; lang?: Lang }) {
  return <>{refs.slice(0, 3).map((r) => (
    <figure key={r.url}>
      <img src={r.thumb} alt={r.title} loading="lazy" />
      <figcaption><a href={r.url} target="_blank" rel="noreferrer">{r.title}</a> · {r.author} · {r.license} <AiLabel kind="reference" lang={lang} source="Wikimedia" /></figcaption>
    </figure>))}</>
}

/** Pictures and videos for one thing; `ready` are pictures already fetched with the recipe. */
export function ReferenceView({ q, kind, lang = 'en', ready, media = 'both' }: {
  q: string; kind: Kind; lang?: Lang; ready?: Reference[]; media?: 'both' | 'picture' | 'video'
}) {
  const [refs, setRefs] = useState<Reference[] | null>(ready ?? null)
  const [error, setError] = useState('')
  const [vids, setVids] = useState<VideoResult | null>(null)
  // Asked for a video but none was found (or search isn't set up): pictures still help.
  const pictures = media !== 'video' || (vids !== null && !vids.videos.length)
  useEffect(() => {
    let live = true
    setError(''); setVids(null)
    if (!ready) { setRefs(null); api.references(q, kind).then((r) => live && setRefs(r)).catch((e: Error) => { if (live) { setRefs([]); setError(e.message) } }) }
    else setRefs(ready)
    if (media !== 'picture') videosFor(q).then((v) => live && setVids(v)).catch(() => live && setVids({ videos: [], searchUrl: `https://www.youtube.com/results?search_query=${encodeURIComponent(q)}`, configured: false }))
    return () => { live = false }
  }, [q, kind, ready, media])
  return (
    <div className="looks-result" aria-live="polite">
      {pictures && (refs === null ? <p className="muted">{word(lang, 'looking')}</p>
        : error ? <p className="error">{error}</p>
        : !refs.length ? <p className="muted">{word(lang, 'none')}</p> : <Pictures refs={refs} lang={lang} />)}
      {media !== 'picture' && vids && (<div className="looks-videos">
        {vids.videos.map((v) => <YouTubeEmbed key={v.id} id={v.id} title={v.title} lang={lang} />)}
        {!vids.videos.length && <a className="btn btn-quiet" href={vids.searchUrl} target="_blank" rel="noreferrer">{word(lang, 'search')} ↗</a>}
      </div>)}
      <p className="muted">{word(lang, 'note')}</p>
    </div>
  )
}
