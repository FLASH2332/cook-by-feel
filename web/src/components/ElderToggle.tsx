import { useElder } from '../lib/elder'

/** Nav / Cook switch for large-print mode. */
export function ElderToggle() {
  const [elder, setElder] = useElder()
  return <button className="elder-toggle chip-btn" aria-pressed={elder} onClick={() => setElder(!elder)}>Aa Large print</button>
}
