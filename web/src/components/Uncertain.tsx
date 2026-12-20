// Calm amber "I'm not sure" lines, in the cook's language, with an "Ask the cook" action where one exists.
import { ASK_PAATI, UNCERTAIN_TAG, uncertaintyText, type Uncertainty } from '../lib/uncertainty'
import type { Lang } from '../types'

export const askPaati = () => document.getElementById('questions')?.scrollIntoView({ behavior: 'smooth', block: 'start' })

export function Uncertain({ items, lang }: { items: Uncertainty[]; lang: Lang }) {
  if (!items.length) return null
  return (
    <ul className="uncertain">
      {items.map((u) => (
        <li key={u.code} className={`uncertain-${u.level}`} lang={lang}>
          <span aria-hidden>ⓘ</span>
          <span>{uncertaintyText(u, lang)}</span>
          {u.action === 'ask_paati' && <button className="link-btn" onClick={askPaati}>{ASK_PAATI[lang]}</button>}
        </li>
      ))}
    </ul>
  )
}

/** Small tag for the Cook screen. */
export const UncertainTag = ({ lang }: { lang: Lang }) => <span className="tag-uncertain" lang={lang}>ⓘ {UNCERTAIN_TAG[lang]}</span>
