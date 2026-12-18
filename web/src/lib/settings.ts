// Small saved settings (localStorage) that every component can read reactively.
import { useSyncExternalStore } from 'react'

const EVENT = 'andaaz-setting'
const subscribe = (cb: () => void) => { window.addEventListener(EVENT, cb); return () => window.removeEventListener(EVENT, cb) }

export const setSetting = (key: string, value: string) => { localStorage.setItem(key, value); window.dispatchEvent(new Event(EVENT)) }

/** An on/off setting: [value, set]. */
export function useFlag(key: string, fallback: boolean): [boolean, (on: boolean) => void] {
  const v = useSyncExternalStore(subscribe, () => localStorage.getItem(key) ?? (fallback ? 'on' : 'off'))
  return [v === 'on', (on) => setSetting(key, on ? 'on' : 'off')]
}
