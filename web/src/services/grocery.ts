// Wave B client: groceries. Fills a Swiggy Instamart cart; paying is always the person's, in Swiggy.
import { api, call } from '../api'

export interface Need {
  id: string; name: string; locals: string[]; forms: string[]; qty: number | null; unit: 'g' | 'ml' | 'pc' | null
  amount: string; swaps: string[]; note: '' | 'skip' | 'have' | 'check' | 'avoid'; tick: boolean
}
export interface Understood { skip: string[]; prefer: string[]; avoid: string[]; notes: string; source: 'model' | 'keywords' | null }
export interface Choice {
  idx: number; name: string; brand: string; pack: string; price: number | null; mrp: number | null; image: string | null
  spinId: string; skuId: string; packs: number; total: number | null; max: number
}
export interface Match { id: string; status: 'sure' | 'ask' | 'none'; reason: string; choices: Choice[]; ideas: string[] }
export interface Address { id: string; address: string; tag: string }
export interface Done { spinId: string; name: string; wanted: number; got: number; status: 'added' | 'capped' | 'out_of_stock' }
export interface CartResult { items: Done[]; notes?: string[]; note?: string; total?: string; problem?: string | null; openUrl: string }
export interface Wish { recipes: { id: string; servings?: number }[]; text?: string; imageBase64?: string }

export const BATCH = 4
/** The address Swiggy sends the person back to: the app's own, the same one login uses. */
export const redirectUri = () => window.location.origin + window.location.pathname

// Coming back from Swiggy lands on the home page (?code=&state=swiggy.…). Point the router at this page before it starts.
if (typeof window !== 'undefined' && new URLSearchParams(window.location.search).get('state')?.startsWith('swiggy.')) {
  window.location.hash = '#/groceries'
}

const demoNeeds: Need[] = [
  { id: 'rice', name: 'rice', locals: [], forms: [], qty: 200, unit: 'g', amount: '200 g', swaps: [], note: '', tick: true },
  { id: 'jaggery', name: 'jaggery', locals: ['vellam'], forms: [], qty: 250, unit: 'g', amount: '250 g', swaps: ['sugar'], note: '', tick: true },
  { id: 'saffron', name: 'saffron', locals: [], forms: [], qty: null, unit: null, amount: 'a pinch', swaps: ['turmeric'], note: '', tick: true },
]
const pick = (n: number, name: string, pack: string, price: number): Choice => ({
  idx: n, name, brand: 'Demo', pack, price, mrp: price + 5, image: null, spinId: `demo-${name}`, skuId: `sku-${name}`, packs: 1, total: price, max: 5 })
const demoMatches: Match[] = [
  { id: 'rice', status: 'sure', reason: '', choices: [pick(0, 'Demo Rice', '1 kg', 80)], ideas: [] },
  { id: 'jaggery', status: 'ask', reason: 'These are different kinds. Pick the one you want.',
    choices: [pick(0, 'Demo Jaggery Powder', '500 g', 60), pick(1, 'Demo Jaggery Block', '500 g', 55)], ideas: [] },
  { id: 'saffron', status: 'none', reason: 'Nothing suitable was found in stock.', choices: [], ideas: ['turmeric'] },
]
let demoConnected = false

export const status = () => api.demo ? Promise.resolve({ connected: demoConnected }) : call<{ connected: boolean }>('GET', '/grocery/status')
export async function connect(): Promise<string | null> {
  if (api.demo) { demoConnected = true; return null }
  return (await call<{ url: string }>('POST', '/grocery/connect', { redirectUri: redirectUri() })).url
}
export const finishConnect = (code: string, state: string) =>
  api.demo ? Promise.resolve({ connected: true }) : call<{ connected: boolean }>('POST', '/grocery/callback', { code, state })
export const disconnect = () => { demoConnected = false; return api.demo ? Promise.resolve({}) : call('DELETE', '/grocery/connection') }
export const addresses = () => api.demo
  ? Promise.resolve({ addresses: [{ id: 'demo', address: 'Demo address (demo data)', tag: 'Home' }], default: 'demo' })
  : call<{ addresses: Address[]; default: string | null }>('GET', '/grocery/addresses')
export const needs = (w: Wish) => api.demo
  ? Promise.resolve({ items: demoNeeds, understood: { skip: [], prefer: [], avoid: [], notes: '', source: null } as Understood, found: [] as string[] })
  : call<{ items: Need[]; understood: Understood; found: string[] }>('POST', '/grocery/needs', w)
export const search = (addressId: string, items: Need[], u: Pick<Understood, 'avoid' | 'prefer'>) => api.demo
  ? Promise.resolve({ results: demoMatches.filter((m) => items.some((i) => i.id === m.id)), pending: [] as string[] })
  : call<{ results: Match[]; pending: string[] }>('POST', '/grocery/search', { addressId, items, avoid: u.avoid, prefer: u.prefer })
export const addToCart = (addressId: string, items: { spinId: string; skuId: string; quantity: number; name: string }[]) => api.demo
  ? Promise.resolve<CartResult>({ items: items.map((i) => ({ spinId: i.spinId, name: i.name, wanted: i.quantity, got: i.quantity, status: 'added' as const })),
    openUrl: 'https://www.swiggy.com/instamart' })
  : call<CartResult>('POST', '/grocery/cart', { addressId, items })
export const undo = (addressId: string) => api.demo
  ? Promise.resolve<CartResult>({ items: [], note: 'Demo: nothing was in a real cart.', openUrl: 'https://www.swiggy.com/instamart' })
  : call<CartResult>('POST', '/grocery/undo', { addressId })

/** Items to search, in groups the server can do inside its time limit. */
export function batches<T>(items: T[], size = BATCH): T[][] {
  const out: T[][] = []
  for (let i = 0; i < items.length; i += size) out.push(items.slice(i, i + size))
  return out
}

/** Packs x price of what is chosen. Items with no price count as 0 (the total is an estimate). */
export const estimate = (rows: Choice[]) => Math.round(rows.reduce((t, c) => t + (c.total ?? 0), 0))

/** True when the server says Swiggy must be connected again (it answers 409 so the app does not sign you out). */
export const needsReconnect = (e: unknown) => (e as { status?: number })?.status === 409
