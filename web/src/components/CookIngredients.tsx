// Ingredients during cook-along: the full list (step 0 and the sidebar/drawer), with the current step's ones marked.
import { t } from '../lib/i18n'
import { UncertainTag } from './Uncertain'
import { amountUncertainties } from '../lib/uncertainty'
import type { Ingredient, Lang, Recipe } from '../types'
import { household, metric, otherName } from './format'

export function IngredientRow({ ing, lang, warn, now = false, swaps = false }: {
  ing: Ingredient; lang: Lang; warn: boolean; now?: boolean; swaps?: boolean
}) {
  const m = metric(ing.amount)
  const swap = swaps ? ing.substitutes[0] : undefined
  return (
    <li className={`${warn ? 'is-allergen' : ''}${now ? ' is-now' : ''}`}>
      <span className="ing-name">{ing.name}{otherName(ing, lang) && <small lang={lang}> {otherName(ing, lang)}</small>}</span>
      <span className="ing-amt">
        {household(ing.amount) ?? ing.amount.phrase}{m && <small>{m}</small>}
        {ing.amount.to_taste && <small>{t(lang, 'toTaste')}</small>}
        {amountUncertainties(ing).length > 0 && <UncertainTag lang={lang} />}
      </span>
      {warn && <span className="ing-warn">⚠ {t(lang, 'allergen')}: {ing.allergens.join(', ')}</span>}
      {swap && <span className="ing-swap">{t(lang, 'swap')}: {swap.name}{ing.substitutes.length > 1 ? ` +${ing.substitutes.length - 1}` : ''}</span>}
    </li>
  )
}

export function CookIngredients({ recipe, lang, current, allergic, swaps = false }: {
  recipe: Recipe; lang: Lang; current: string[]; allergic: boolean; swaps?: boolean
}) {
  return (
    <ul className="cook-ing-list">
      {recipe.ingredients.map((x) => (
        <IngredientRow key={x.id} ing={x} lang={lang} warn={allergic && x.allergens.length > 0} now={current.includes(x.id)} swaps={swaps} />
      ))}
    </ul>
  )
}
