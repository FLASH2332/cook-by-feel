import type { Ingredient, Lang } from '../types'
import { AiLabel } from './AiLabel'
import { Uncertain } from './Uncertain'
import { amountUncertainties } from '../lib/uncertainty'
import { useProof } from '../lib/useProof'
import { household, metric } from './format'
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
  const proof = useProof()
  const a = i.amount
  const confirmed = a.confirmed || a.source === 'paati'
  const hh = household(a)
  const m = metric(a)
  return (
    <li className={`ingredient${proof?.selected?.id === i.id ? ' is-selected' : ''}`}
      onClick={() => { proof?.select({ kind: 'ingredient', id: i.id }); if (proof?.enabled && a.frame_s !== null) seek(a.frame_s) }}>
      <div className="ing-head">
        <h3>{i.name}</h3>
        {i.local_names.length > 0 && <span className="local" lang="ta">{i.local_names.join(', ')}</span>}
      </div>
      <div className="andaaz-line ing-amount">
        <span className="phrase">{a.phrase ?? hh ?? '—'}</span>
        <span className="dots" aria-hidden />
        <span className="measure">{m ?? hh ?? 'not measured'}</span>
      </div>
      {a.source === 'code' && <AiLabel kind="estimate" lang={lang} />}
      <p className="ing-meta">
        {hh && m && hh !== a.phrase && <span className="household">{hh}</span>}
        <Provenance amount={a} />
        {confirmed && <span className="chip chip-leaf">confirmed by Paati</span>}
        {a.to_taste && <span className="chip">to taste: asked Paati; fallback range</span>}
        {i.allergens.map((x) => <span key={x} className="chip chip-chilli">{x}</span>)}
      </p>
      {a.quote && <p className="quote" lang="ta">“{a.quote}”</p>}
      {i.detail && (
        <p className="ing-detail">
          {i.detail}{i.detail_quote && <span lang="ta"> (“{i.detail_quote}”)</span>}
          {i.detail_frame_s !== null && <> <button className="link-btn" onClick={() => seek(i.detail_frame_s!)}>see it</button></>}
        </p>
      )}
      <Uncertain items={amountUncertainties(i)} lang={lang} />
      {i.role && <p className="role">Why it's there: {i.role} <AiLabel kind="hint" lang={lang} /></p>}
      <div className="item-actions">
        <Swaps ing={i} />
        {a.frame_s !== null && <button className="link-btn" onClick={() => seek(a.frame_s!)}>See the frame</button>}
        {proof?.enabled && <button className="link-btn proof-btn">Show proof</button>}
        <IngredientYours key={JSON.stringify(a)} i={i} />
      </div>
    </li>
  )
}
