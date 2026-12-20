// Opening the help sheets from anywhere (the "How do I do this?" and "Check my dish" buttons, and the sous-chef's
// show_reference / check_dish tools): a tiny event bus; components/CookHelp.tsx listens and shows the sheet.
import type { Step, Utensil } from '../../types'

export type HelpRequest =
  | { kind: 'reference'; query: string; topics?: string[]; media?: 'both' | 'picture' | 'video' }
  | { kind: 'check'; camera?: boolean } // camera: the live view is on

const bus = new EventTarget()
/** The live camera of the open "Check my dish" sheet, so a tool can use it: take a photo (its verdict, in words). */
export const camera: { snap: (() => Promise<string>) | null; error: string } = { snap: null, error: '' }

export const openHelp = (r: HelpRequest | null) => { bus.dispatchEvent(new CustomEvent('help', { detail: r })) }
export function onHelp(fn: (r: HelpRequest | null) => void): () => void {
  const h = (e: Event) => fn((e as CustomEvent<HelpRequest | null>).detail)
  bus.addEventListener('help', h)
  return () => bus.removeEventListener('help', h)
}

/** Open the sheet with the camera on and wait for it (the browser may ask the cook first). */
export async function openCamera(waitMs = 15_000): Promise<string> {
  camera.error = ''
  openHelp({ kind: 'check', camera: true })
  for (let t = 0; t < waitMs && !camera.snap && !camera.error; t += 200) await new Promise((r) => setTimeout(r, 200))
  return camera.snap ? 'The camera is on. Ask the cook to point it at the dish; call take_photo when they are ready.'
    : camera.error || 'Still waiting for the cook to allow the camera.'
}

/** What a step might need explaining: utensils named in it, then the step itself in a few words. */
export function helpTopics(step: Pick<Step, 'text_en'>, utensils: Pick<Utensil, 'name'>[]): string[] {
  const text = step.text_en.toLowerCase()
  const tools = utensils.map((u) => u.name).filter((n) => text.includes(n.toLowerCase()))
  const phrase = step.text_en.split(/[.;]/)[0].split(' ').slice(0, 8).join(' ').trim()
  return [...new Set([...tools, ...(phrase ? [phrase] : [])])]
}
