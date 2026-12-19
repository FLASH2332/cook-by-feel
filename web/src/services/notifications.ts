// Wave B client: notifications (the bell, the inbox, and a popup when a new one arrives).
import { api, call } from '../api'

export interface Note { id: string; kind: string; title: string; body: string; link: string; read: boolean }
export interface Notes { notifications: Note[]; unread: number }

const DEMO: Notes = { unread: 1, notifications: [
  { id: 'demo1', kind: 'recipe_ready', title: 'Demo: your recipe is ready', body: 'Demo data. Nothing is saved.', link: '/recipe/demo-pongal', read: false }] }

export const listNotes = (): Promise<Notes> => api.demo ? Promise.resolve(DEMO) : call('GET', '/notifications')
export const markRead = (what: { ids: string[] } | { all: true }): Promise<Notes> =>
  api.demo ? Promise.resolve({ ...DEMO, unread: 0 }) : call('POST', '/notifications/read', what)

/** Only paths inside the app: the server checks too, this is the second lock. */
export const safeLink = (l: string) => /^\/(?!\/)[^\\:\s]*$/.test(l)

/** Ids newer than the last one this browser has shown, newest last. Pure, for the poller. */
export function fresh(notes: Note[], seen: string | null): Note[] {
  return notes.filter((n) => !n.read && (seen === null || n.id > seen)).sort((a, b) => (a.id < b.id ? -1 : 1))
}
