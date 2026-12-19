// Opening the help sheets from anywhere (the "How do I do this?" and "Check my dish" buttons, and the sous-chef's
// show_reference / check_dish tools): a tiny event bus; components/CookHelp.tsx listens and shows the sheet.
import type { Step, Utensil } from '../../types'

export type HelpRequest =
  | { kind: 'reference'; query: string; topics?: string[]; media?: 'both' | 'picture' | 'video' }
  | { kind: 'check' }

const bus = new EventTarget()
export const openHelp = (r: HelpRequest) => { bus.dispatchEvent(new CustomEvent('help', { detail: r })) }
export function onHelp(fn: (r: HelpRequest) => void): () => void {
  const h = (e: Event) => fn((e as CustomEvent<HelpRequest>).detail)
  bus.addEventListener('help', h)
  return () => bus.removeEventListener('help', h)
}

/** What a step might need explaining: utensils named in it, then the step itself in a few words. */
export function helpTopics(step: Pick<Step, 'text_en'>, utensils: Pick<Utensil, 'name'>[]): string[] {
  const text = step.text_en.toLowerCase()
  const tools = utensils.map((u) => u.name).filter((n) => text.includes(n.toLowerCase()))
  const phrase = step.text_en.split(/[.;]/)[0].split(' ').slice(0, 8).join(' ').trim()
  return [...new Set([...tools, ...(phrase ? [phrase] : [])])]
}
