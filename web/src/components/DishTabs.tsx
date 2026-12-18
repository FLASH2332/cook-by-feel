import type { Recipe } from '../types'
import './DishTabs.css'

// Tabs for a video with several dishes; "All" shows everything. Renders nothing for a one-dish recipe.
export function DishTabs({ recipe, value, onChange }: { recipe: Recipe; value: string | null; onChange: (id: string | null) => void }) {
  if (!recipe.dishes?.length) return null
  const tabs: [string | null, string, number][] = [[null, 'All', recipe.steps.length],
    ...recipe.dishes.map((d): [string, string, number] => [d.id, d.title, d.step_ids.length])]
  return (
    <div className="dish-tabs" role="tablist" aria-label="Dishes in this video">
      {tabs.map(([id, title, n]) => (
        <button key={id ?? 'all'} role="tab" aria-selected={value === id} onClick={() => onChange(id)}>
          {title}<small>{n} steps</small>
        </button>
      ))}
    </div>
  )
}
