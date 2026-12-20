import type { Ingredient, Lang } from '../types'
import { AiLabel } from './AiLabel'
import { Uncertain, UncertainTag } from './Uncertain'
import { amountUncertainties } from '../lib/uncertainty'
import { household, metric, otherName } from './format'
import { Provenance } from './Provenance'
import { Swaps } from './Swaps'
import { IngredientYours } from './Yours'

export function Ingredients({ items, seek, lang = 'en' }: { items: Ingredient[]; seek: (t: number) => void; lang?: Lang }) {
  return (
    <ul className="ingredients">
      {items.map((i) => <Row key={i.id} i={i} seek={seek} lang={lang} />)}
    </ul>
  )
}

function Row({ i, seek, lang }: { i: Ingredient; seek: (t: number) => void; lang: Lang }) {
  const a = i.amount
  const confirmed = a.confirmed || a.source === 'paati'
  const hh = household(a)
  const m = metric(a)
  const unsure = amountUncertainties(i)
  return (
    <li><details className="ingredient">
      <summary>
        <span className="ing-head">
          <b>{i.name}</b>
          {otherName(i, lang) && <span className="local" lang={lang}>{otherName(i, lang)}</span>}
          {i.allergens.map((x) => <span key={x} className="chip chip-chilli">{x}</span>)}
          {confirmed && <span className="chip chip-leaf">✓ confirmed</span>}
          {unsure.length > 0 && <UncertainTag lang={lang} />}
        </span>
        <span className="andaaz-line ing-amount">
          <span className="phrase">{a.phrase ?? hh ?? '—'}</span>
          <span className="dots" aria-hidden />
          <span className="measure">{m ?? hh ?? 'not measured'}</span>
        </span>
      </summary>
      <div className="ing-more">
      <p className="ing-meta">
        {hh && m && hh !== a.phrase && <span className="household">{hh}</span>}
        <Provenance amount={a} />
        {a.source === 'code' && <AiLabel kind="estimate" lang={lang} />}
        {a.to_taste && <span className="chip">to taste: fallback range</span>}
      </p>
      {a.quote && <p className="quote" lang="ta">“{a.quote}”</p>}
      {i.detail && (
        <p className="ing-detail">
          {i.detail}{i.detail_quote && <span lang="ta"> (“{i.detail_quote}”)</span>}
          {i.detail_frame_s !== null && <> <button className="link-btn" onClick={() => seek(i.detail_frame_s!)}>see it</button></>}
        </p>
      )}
      <Uncertain items={unsure} lang={lang} />
      {i.role && <p className="role">Why it's there: {i.role} <AiLabel kind="hint" lang={lang} /></p>}
      <div className="item-actions">
        <Swaps ing={i} />
        {a.frame_s !== null && <button className="link-btn" onClick={() => seek(a.frame_s!)}>▶ See the frame</button>}
        <IngredientYours key={JSON.stringify(a)} i={i} />
      </div>
      </div>
    </details></li>
  )
}
