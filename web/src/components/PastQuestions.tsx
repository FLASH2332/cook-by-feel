// "Past questions": what this cook asked the sous-chef before, across sessions, with a Clear button.
import { useState } from 'react'
import { pastClear, pastList, type Past } from '../services/agentTools'
import type { Lang } from '../types'

const L = {
  title: ['Past questions', 'पिछले सवाल', 'முந்தைய கேள்விகள்'],
  clear: ['Clear', 'मिटाएँ', 'அழி'],
  none: ['Nothing yet.', 'अभी कुछ नहीं।', 'இன்னும் எதுவும் இல்லை.'],
} satisfies Record<string, [string, string, string]>
const w = (lang: Lang, k: keyof typeof L) => L[k][{ en: 0, hi: 1, ta: 2 }[lang]]

export function PastQuestions({ lang }: { lang: Lang }) {
  const [items, setItems] = useState<Past[] | null>(null)
  const load = () => void pastList().then(setItems).catch(() => setItems([]))
  return (
    <details className="sous-past" onToggle={(e) => { if ((e.currentTarget as HTMLDetailsElement).open) load() }}>
      <summary>{w(lang, 'title')}</summary>
      {items && (items.length === 0 ? <p className="muted">{w(lang, 'none')}</p> : (<>
        <ul>{items.map((p) => <li key={p.at}><b>{p.question}</b> <span className="muted">{p.reply}</span></li>)}</ul>
        <button className="btn btn-quiet" onClick={() => void pastClear().then(() => setItems([]))}>{w(lang, 'clear')}</button>
      </>))}
    </details>
  )
}
