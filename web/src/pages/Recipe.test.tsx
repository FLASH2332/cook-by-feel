// @vitest-environment jsdom
// A recipe waiting on answers is reloaded every 10 s: the video must keep its address, or it starts over.
import { act, cleanup, render } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, expect, it, vi } from 'vitest'
import { api } from '../api'
import Recipe from './Recipe'

afterEach(() => { cleanup(); vi.useRealTimers(); vi.restoreAllMocks() })

it('keeps the playing video address across reloads', async () => {
  const base = await api.getRecipe('demo-pongal')
  vi.useFakeTimers()
  let n = 0
  const got = vi.spyOn(api, 'getRecipe').mockImplementation(async () => ({ ...base, status: 'ASKING', videoUrl: `https://x/v.mp4?sig=${++n}` }))
  render(<MemoryRouter initialEntries={['/recipe/demo-pongal']}><Routes><Route path="/recipe/:id" element={<Recipe />} /></Routes></MemoryRouter>)
  await act(async () => { await vi.advanceTimersByTimeAsync(25_000) })
  expect(got.mock.calls.length).toBeGreaterThan(1)
  expect(document.querySelector('.video-dock video')!.getAttribute('src')).toBe('https://x/v.mp4?sig=1')
})
