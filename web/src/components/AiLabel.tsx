// A small label on anything a model or code produced rather than the cook. Hidden by the "show AI labels" setting.
import { useCallback, useRef, useState } from 'react'
import { useDismiss } from '../lib/useDismiss'
import { DISCLOSURE, disclosureLong, disclosureText, type DisclosureKind, type Maker } from '../lib/disclosure'
import { useFlag } from '../lib/settings'
import { savedLang } from './format'
import type { Lang } from '../types'

export const AI_LABELS_KEY = 'andaaz-ai-labels'
const ICON: Record<Maker, string> = { model: '✦', code: '⚙', video: '🎞', other: '🖼' }

export function AiLabel({ kind, lang, source }: { kind: DisclosureKind; lang?: Lang; source?: string }) {
  const [on] = useFlag(AI_LABELS_KEY, true)
  if (!on) return null
  const l = lang ?? savedLang()
  return (
    <span className={`ai-label ai-${DISCLOSURE[kind].maker}`} title={disclosureLong(kind, l)}>
      <span aria-hidden>{ICON[DISCLOSURE[kind].maker]}</span>{disclosureText(kind, l)}{source && <> · {source}</>}
    </span>
  )
}

/** Recipe header: "What is AI-written here?" popover (with the kinds) and the show-labels switch. */
export function AiExplainer({ lang }: { lang: Lang }) {
  const [open, setOpen] = useState(false)
  const [on, setOn] = useFlag(AI_LABELS_KEY, true)
  const box = useRef<HTMLSpanElement>(null)
  useDismiss(open, useCallback(() => setOpen(false), []), box)
  return (
    <span className="ai-explainer" ref={box}>
      <button className="btn btn-quiet" aria-expanded={open} aria-controls="ai-pop" onClick={() => setOpen(!open)}>✦ What is AI-written here?</button>
      {open && (
        <div id="ai-pop" className="ai-pop" role="dialog" aria-label="What is AI-written here?">
          <p>Quotes are the cook's own words, and confirmed amounts came from them. Everything below is written by a model or by code, and is labelled:</p>
          <ul>
            {(Object.keys(DISCLOSURE) as DisclosureKind[]).map((k) => (
              <li key={k}><AiLabelAlways kind={k} lang={lang} /> <span>{disclosureLong(k, lang)}</span></li>
            ))}
          </ul>
          <label className="ai-switch"><input type="checkbox" checked={on} onChange={(e) => setOn(e.target.checked)} /> Show AI labels</label>
          <button className="btn btn-quiet" onClick={() => setOpen(false)}>Close</button>
        </div>
      )}
    </span>
  )
}

const AiLabelAlways = ({ kind, lang }: { kind: DisclosureKind; lang: Lang }) => (
  <span className={`ai-label ai-${DISCLOSURE[kind].maker}`}><span aria-hidden>{ICON[DISCLOSURE[kind].maker]}</span>{disclosureText(kind, lang)}</span>
)
