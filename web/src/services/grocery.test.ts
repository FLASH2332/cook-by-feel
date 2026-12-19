import { describe, expect, it } from 'vitest'
import { batches, estimate, needsReconnect, type Choice } from './grocery'

const c = (total: number | null) => ({ total }) as Choice

describe('groceries service helpers', () => {
  it('splits searches into small batches', () => {
    expect(batches([1, 2, 3, 4, 5, 6, 7, 8, 9]).map((b) => b.length)).toEqual([4, 4, 1])
    expect(batches([])).toEqual([])
  })
  it('estimates the total, pricing unknown items as 0', () => {
    expect(estimate([c(80.4), c(60), c(null)])).toBe(140)
  })
  it('recognises the reconnect answer', () => {
    expect(needsReconnect({ status: 409 })).toBe(true)
    expect(needsReconnect({ status: 401 })).toBe(false)
    expect(needsReconnect(new Error('x'))).toBe(false)
  })
})
