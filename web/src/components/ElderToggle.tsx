import { useElder } from '../lib/elder'

/** Large-print switch. Lives top-right in the header on every page. */
export function ElderToggle() {
  const [elder, setElder] = useElder()
  return (
    <button className="elder-toggle" aria-pressed={elder} aria-label="Large print" onClick={() => setElder(!elder)}>
      Aa<span className="elder-long">&nbsp;Large print</span>
    </button>
  )
}
