// Substitutes per ingredient, recipe variants, and safe swaps for the cook-along allergy check.
// The words are the model's; which allergies a swap avoids was decided by code (andaaz/swaps.py).
import type { Ingredient, Lang, Recipe, Substitute, Variant } from '../types'
import { AiLabel } from './AiLabel'
import './Swaps.css'

const SAFE_FOR: Record<Lang, (a: string) => string> = {
  en: (a) => `safe swap for ${a} allergy`, hi: (a) => `${a} एलर्जी के लिए सुरक्षित`, ta: (a) => `${a} ஒவ்வாமைக்கு பாதுகாப்பானது`,
}
const SAFE_TITLE: Record<Lang, string> = {
  en: 'Safe swaps', hi: 'सुरक्षित विकल्प', ta: 'பாதுகாப்பான மாற்றுகள்',
}
const NO_SAFE: Record<Lang, string> = {
  en: 'No checked swap; leave it out or ask the family.', hi: 'कोई जाँचा हुआ विकल्प नहीं; छोड़ दें या घर वालों से पूछें।',
  ta: 'சரிபார்த்த மாற்று இல்லை; தவிர்க்கவும் அல்லது வீட்டில் கேளுங்கள்.',
}

function SwapItem({ s, lang = 'en' }: { s: Substitute; lang?: Lang }) {
  return (
    <li className="swap">
      <p className="swap-head">
        <b>{s.name}</b> <AiLabel kind="suggestion" lang={lang} />
        {s.ratio_note && <span className="muted">{s.ratio_note}</span>}
      </p>
      {(s.allergen_free_for.length > 0 || s.allergens.length > 0) && (
        <p className="swap-chips">
          {s.allergen_free_for.map((a) => <span key={a} className="chip chip-leaf">{SAFE_FOR[lang](a)}</span>)}
          {s.allergens.map((a) => <span key={a} className="chip chip-chilli">contains {a}</span>)}
        </p>
      )}
      <p className="swap-why">{s.why}</p>
      {s.changes && <p className="swap-changes">What changes: {s.changes}</p>}
    </li>
  )
}

export function Swaps({ ing }: { ing: Ingredient }) {
  if (!ing.substitutes?.length) return null
  return (
    <details className="swaps">
      <summary>Swaps ({ing.substitutes.length})</summary>
      <ul>{ing.substitutes.map((s) => <SwapItem key={s.name} s={s} />)}</ul>
    </details>
  )
}

export function Variants({ variants }: { variants: Variant[] }) {
  if (!variants?.length) return null
  return (
    <section className="variants">
      <h2>Ways to change it</h2>
      <p className="muted">How families commonly make this dish differently. Suggestions, not from Paati's video.</p>
      <ul>
        {variants.map((v) => (
          <li key={v.name} className="variant">
            <h3>{v.name} <AiLabel kind="suggestion" /></h3>
            <p>{v.why}</p>
            <ul className="variant-changes">{v.changes.map((c) => <li key={c}>{c}</li>)}</ul>
          </li>
        ))}
      </ul>
    </section>
  )
}

/** For each ingredient with an allergen: the swaps code checked as free of that ingredient's allergens. */
export function SafeSwaps({ recipe, lang }: { recipe: Recipe; lang: Lang }) {
  const affected = recipe.ingredients.filter((i) => i.allergens.length > 0)
  return (
    <div className="safe-swaps">
      <h2>{SAFE_TITLE[lang]}</h2>
      {affected.map((i) => {
        const safe = (i.substitutes ?? []).filter((s) => s.allergen_free_for.length > 0)
        return (
          <div key={i.id} className="safe-swap">
            <h3>{i.name} <span className="chip chip-chilli">{i.allergens.join(', ')}</span></h3>
            {safe.length > 0
              ? <ul>{safe.map((s) => <SwapItem key={s.name} s={s} lang={lang} />)}</ul>
              : <p className="muted">{NO_SAFE[lang]}</p>}
          </div>
        )
      })}
    </div>
  )
}
