import { expect, it } from 'vitest'
import { mockApi } from './mock'
import { demoRescue } from './rescue'

it('the demo mock answers a mistake with canned options and the disclosure', async () => {
  const r = await mockApi.rescue('pongal', 'the pongal is too sweet', 'en', null, false)
  expect(r.problems).toEqual([{ id: 'sweet', label: 'too sweet' }])
  expect(r.options.map((o) => o.id)).toEqual(['sweet.base', 'sweet.salt_lemon'])
  expect(r.disclosure).toMatch(/not from the video/)
})

it('milk fixes are left out, with the reason, for an allergic cook', () => {
  const r = demoRescue('too spicy', true)
  expect(r.options.map((o) => o.id)).toEqual(['spicy.coconut'])
  expect(r.filtered).toEqual([expect.objectContaining({ id: 'spicy.curd', why: expect.stringMatching(/milk/) })])
})
