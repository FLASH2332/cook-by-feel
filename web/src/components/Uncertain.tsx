// Calm amber "I'm not sure" lines, in the cook's language, with an "Ask the cook" action where one exists.
import { ASK_PAATI, UNCERTAIN_TAG, uncertaintyText, type Uncertainty } from '../lib/uncertainty'
import type { Lang } from '../types'

const ASK = 'andaaz-ask-cook'
const askCook = () => { window.dispatchEvent(new Event(ASK)) }
/** The recipe page listens, to open the questions for the cook; returns the stop function. */
export const onAskCook = (fn: () => void) => { window.addEventListener(ASK, fn); return () => window.removeEventListener(ASK, fn) }

export function Uncertain({ items, lang }: { items: Uncertainty[]; lang: Lang }) {
  if (!items.length) return null
  return (
    <ul className="uncertain">
      {items.map((u) => (
        <li key={u.code} className={`uncertain-${u.level}`} lang={lang}>
          <span aria-hidden>ⓘ</span>
          <span>{uncertaintyText(u, lang)}</span>
          {u.action === 'ask_paati' && <button className="link-btn" onClick={askCook}>{ASK_PAATI[lang]}</button>}
        </li>
      ))}
    </ul>
  )
}

/** Small tag for the Cook screen. */
export const UncertainTag = ({ lang }: { lang: Lang }) => <span className="tag-uncertain" lang={lang}>ⓘ {UNCERTAIN_TAG[lang]}</span>
