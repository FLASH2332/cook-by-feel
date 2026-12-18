// "Why each ingredient": ingredients grouped by the role tags code derived (andaaz/roles.py),
// with a health lens that shows general nutrition hints from a code table.
import { useState } from 'react'
import type { Ingredient, RoleTag } from '../types'
import { AiLabel } from './AiLabel'
import './Swaps.css'

const TAGS: [RoleTag, string][] = [
  ['sweetness', 'Sweetness'], ['flavour', 'Flavour'], ['aroma', 'Aroma'], ['texture', 'Texture'],
  ['colour', 'Colour'], ['souring', 'Sourness'], ['heat', 'Heat'], ['binding', 'Binding'], ['health', 'Health'],
]

export function Roles({ items }: { items: Ingredient[] }) {
  const [health, setHealth] = useState(false)
  const groups = TAGS.map(([tag, label]) => [label, items.filter((i) => i.role_tags?.includes(tag))] as const)
    .filter(([, list]) => list.length > 0)
  if (groups.length === 0) return null
  return (
    <section className="roles">
      <div className="roles-head">
        <h2>Why each ingredient <AiLabel kind="hint" /></h2>
        <button className="chip-toggle" aria-pressed={health} onClick={() => setHealth(!health)}>Health lens</button>
      </div>
      {health && <p className="note">General information about each ingredient, not about these amounts. Not medical advice.</p>}
      {groups.map(([label, list]) => (
        <div key={label} className="role-group">
          <h3>{label}</h3>
          <ul>
            {list.map((i) => (
              <li key={i.id}>
                <b>{i.name}</b>{i.role && <span className="muted"> — {i.role}</span>}
                {health && i.nutrition?.length > 0 && (
                  <span className="role-nutrition">{i.nutrition.map((n) => <span key={n} className="chip chip-plain">{n}</span>)}</span>
                )}
              </li>
            ))}
          </ul>
        </div>
      ))}
    </section>
  )
}
