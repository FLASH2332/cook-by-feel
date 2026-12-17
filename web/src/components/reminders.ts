// In-app reminders: stored in localStorage, fired with the Notification API by setTimeout while a tab is open.
// Re-armed whenever the app loads (this module runs at startup because Plan imports it).
export interface Reminder { id: string; at: string; text: string; fired?: boolean }

const KEY = 'andaaz-reminders'
const MAX_DELAY = 2 ** 31 - 1 // setTimeout overflows past ~24.8 days and would fire at once
const timers = new Map<string, number>()

export const loadReminders = (): Reminder[] => JSON.parse(localStorage.getItem(KEY) ?? '[]')
const save = (rs: Reminder[]) => localStorage.setItem(KEY, JSON.stringify(rs))

function fire(r: Reminder) {
  save(loadReminders().map((x) => (x.id === r.id ? { ...x, fired: true } : x)))
  try {
    if (Notification.permission === 'granted') { new Notification('Andaaz', { body: r.text }); return }
  } catch { /* Android Chrome only allows notifications from a service worker */ }
  alert(r.text)
}

function arm(r: Reminder) {
  clearTimeout(timers.get(r.id))
  const wait = new Date(r.at).getTime() - Date.now()
  if (r.fired || wait < 0) return
  timers.set(r.id, window.setTimeout(() => (wait > MAX_DELAY ? arm(r) : fire(r)), Math.min(wait, MAX_DELAY)))
}

export async function addReminder(r: Reminder) {
  if ('Notification' in window && Notification.permission === 'default') await Notification.requestPermission()
  save([...loadReminders().filter((x) => x.id !== r.id), r])
  arm(r)
}

export function removeReminder(id: string) {
  clearTimeout(timers.get(id))
  save(loadReminders().filter((x) => x.id !== id))
}

loadReminders().forEach(arm)
