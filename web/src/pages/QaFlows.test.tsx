// @vitest-environment jsdom
// Regressions from browser QA: Paati's second tap, and the upload progress page surviving a dropped connection.
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, expect, it, vi } from 'vitest'
import { api, ApiError } from '../api'
import type { RecipeState } from '../types'
import Ask from './Ask'
import Upload from './Upload'

afterEach(() => { cleanup(); vi.restoreAllMocks(); vi.useRealTimers() })

it('shows "already answered" for a link whose question was answered', async () => {
  vi.spyOn(api, 'getAsk').mockResolvedValue({ recipeTitle: 'Pongal', clipUrl: null, start_s: 0, end_s: 1,
    question: { id: 'q1', status: 'answered', text_en: 'How much?', text_ta: '', text_hi: '' } } as never)
  render(<MemoryRouter initialEntries={['/ask/t']}><Routes><Route path="/ask/:token" element={<Ask />} /></Routes></MemoryRouter>)
  expect(await screen.findByText('This one is already answered')).toBeTruthy()
})

it('keeps polling through a dropped connection, and offers another video after a failure', async () => {
  vi.useFakeTimers()
  const state = (status: RecipeState['status'], stage = ''): RecipeState =>
    ({ status, stage, progress: { done: 1, total: 3 }, recipe: null, videoUrl: null })
  const get = vi.spyOn(api, 'getRecipe')
    .mockResolvedValueOnce(state('PROCESSING', 'Reading'))
    .mockRejectedValueOnce(new ApiError(0, 'No connection'))
    .mockResolvedValue(state('FAILED', 'We could not read this video'))
  render(<MemoryRouter initialEntries={['/upload?id=abc']}><Routes><Route path="/upload" element={<Upload />} /></Routes></MemoryRouter>)
  await act(() => vi.advanceTimersByTimeAsync(0))
  await act(() => vi.advanceTimersByTimeAsync(2000))
  expect(screen.getByText('Lost the connection. Retrying…')).toBeTruthy()
  await act(() => vi.advanceTimersByTimeAsync(4000))
  expect(get).toHaveBeenCalledTimes(3)
  expect(screen.queryByText('Lost the connection. Retrying…')).toBeNull()
  fireEvent.click(screen.getByText('Try another video'))
  expect(screen.getByText('Upload a cooking video')).toBeTruthy()
})
