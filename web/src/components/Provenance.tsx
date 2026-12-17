import type { Amount } from '../types'
import { SOURCE_LABEL } from './format'

// Where a value came from, and how sure we are.
export function Provenance({ amount }: { amount: Amount }) {
  const pct = Math.round(amount.confidence * 100)
  return (
    <span className="chip chip-plain" title={`Source: ${SOURCE_LABEL[amount.source]}, confidence ${pct}%`}>
      {SOURCE_LABEL[amount.source]}
      <span className="meter" aria-label={`confidence ${pct}%`}><i style={{ width: `${pct}%` }} /></span>
    </span>
  )
}
