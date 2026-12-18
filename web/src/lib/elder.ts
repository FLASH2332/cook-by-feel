// Large-print elder mode: a saved setting plus a root class (`html.elder`) that index.css turns into big type,
// high contrast, big tap targets and one step per screen. `?elder=1` / `?elder=0` in the URL overrides and is saved.
import { useEffect } from 'react'
import { useFlag } from './settings'

export const ELDER_KEY = 'andaaz-elder'

/** ?elder=1 may sit before the # (normal query) or inside the hash route. */
export const elderFromUrl = (href: string): boolean | null => {
  const m = href.match(/[?&]elder=([01])\b/)
  return m ? m[1] === '1' : null
}

export function useElder(): [boolean, (on: boolean) => void] {
  return useFlag(ELDER_KEY, false)
}

/** Mount once (App): applies the URL override, then keeps the root class in step with the setting. */
export function useElderRoot() {
  const [elder, setElder] = useElder()
  useEffect(() => {
    const url = elderFromUrl(location.href)
    if (url !== null) setElder(url)
  }, []) // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { document.documentElement.classList.toggle('elder', elder) }, [elder])
}
