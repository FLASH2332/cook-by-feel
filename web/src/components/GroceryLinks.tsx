// Search links for each shopping item on Indian grocery apps. Links only: nothing is ordered.
import { groceryLinks, groceryQuery } from '../lib/export'
import type { Ingredient, ShoppingItem } from '../types'

export function GroceryLinks({ items, ingredients }: { items: ShoppingItem[]; ingredients: Ingredient[] }) {
  return (
    <details className="grocery">
      <summary>Find these on a grocery app</summary>
      <ul>
        {items.map((s) => {
          const q = groceryQuery(s, ingredients)
          return (
            <li key={s.name}><b>{q}</b>
              <span>{groceryLinks(q).map((l) => <a key={l.name} href={l.url} target="_blank" rel="noopener noreferrer">{l.name}</a>)}</span>
            </li>
          )
        })}
      </ul>
      <p className="muted">Opens a search on that app. Andaaz does not order anything; prices and stock are the app's.</p>
    </details>
  )
}
