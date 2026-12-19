import { describe, expect, it } from 'vitest'
import { parseLeads } from './calendar'

describe('lead days', () => {
  it('reads "7, 1" and refuses nonsense', () => {
    expect(parseLeads('7, 1')).toEqual([7, 1])
    expect(parseLeads('3')).toEqual([3])
    for (const bad of ['', 'a', '-1', '31', '1.5', '1 2 3 4 5 6']) expect(parseLeads(bad)).toBeNull()
  })
})
