// Wave B client: calendar (Nylas) and what is coming up. Festivals work for everyone, connected or not.
import { api, call } from '../api'

export interface Suggestion { dish: string; recipeId: string | null; title: string | null; sample: boolean; prep: string | null; link: string }
export interface UpItem { id: string; kind: 'festival' | 'event'; name: string; date: string; daysUntil: number; servings: number; suggestions: Suggestion[]; link: string }
export interface Upcoming { items: UpItem[]; expired: boolean; error: string | null }
export interface CalendarView {
  available: boolean; connected: boolean; provider: string | null; email: string | null; expired: boolean; error: string | null
  calendars: { id: string; name: string; primary: boolean }[]
  settings: { calendarId: string | null; calendarName: string | null; leadDays: number[]; festivals: boolean; emailOptIn: boolean; emailActive: boolean | null }
}
export type Provider = 'google' | 'microsoft'

const DEMO_VIEW: CalendarView = { available: true, connected: true, provider: 'google', email: 'demo@example.com', expired: false, error: null,
  calendars: [{ id: 'd1', name: 'Demo family calendar', primary: false }],
  settings: { calendarId: 'd1', calendarName: 'Demo family calendar', leadDays: [7, 1], festivals: true, emailOptIn: false, emailActive: null } }
const DEMO_UP: Upcoming = { expired: false, error: null, items: [
  { id: 'demo-diwali', kind: 'festival', name: 'Demo: Diwali', date: '2027-10-29', daysUntil: 7, servings: 12, link: '/recipe/demo-pongal/plan',
    suggestions: [{ dish: 'laddu', recipeId: 'demo-pongal', title: 'Sakkarai pongal (demo)', sample: true, prep: null, link: '/recipe/demo-pongal/plan' }] }] }

export const getView = (): Promise<CalendarView> => api.demo ? Promise.resolve(DEMO_VIEW) : call('GET', '/calendar/list')
export const getUpcoming = (): Promise<Upcoming> => api.demo ? Promise.resolve(DEMO_UP) : call('GET', '/calendar/upcoming')
export const saveSettings = (s: Partial<{ calendarId: string | null; leadDays: number[]; festivals: boolean; emailOptIn: boolean }>): Promise<CalendarView> =>
  api.demo ? Promise.resolve(DEMO_VIEW) : call('PATCH', '/calendar/settings', s)
export const disconnect = (): Promise<CalendarView> => api.demo ? Promise.resolve({ ...DEMO_VIEW, connected: false }) : call('DELETE', '/calendar/connection')
export const checkNow = (): Promise<{ sent: number }> => api.demo ? Promise.resolve({ sent: 0 }) : call('POST', '/calendar/check')

/** The address Nylas sends people back to: this page before the #, which must be in the server's APP_URLS list. */
export const returnAddress = () => window.location.origin + window.location.pathname

/** Ask for the sign-in address, then leave for the provider's page. */
export async function connect(provider: Provider): Promise<void> {
  const { url } = await call<{ url: string }>('POST', '/calendar/connect', { provider, redirectUri: returnAddress() })
  window.location.assign(url)
}

export const CONNECTED = 'andaaz-calendar-connected'

/** Nylas sent the person back with ?code=&state= (to the home page): finish on the server (the code works once),
 *  then tell the calendar page, with an error text or null. */
export async function finishConnect(params: URLSearchParams): Promise<void> {
  let error: string | null = null
  try { await call('POST', '/calendar/callback', { code: params.get('code') ?? '', state: params.get('state') ?? '' }) }
  catch (e) { error = (e as Error).message }
  window.dispatchEvent(new CustomEvent(CONNECTED, { detail: error }))
}

/** "Lead days" as people say it: "7, 1" <-> [7, 1]. */
export const parseLeads = (text: string): number[] | null => {
  const n = text.split(/[,\s]+/).filter(Boolean).map(Number)
  return n.length >= 1 && n.length <= 5 && n.every((d) => Number.isInteger(d) && d >= 0 && d <= 30) ? n : null
}
