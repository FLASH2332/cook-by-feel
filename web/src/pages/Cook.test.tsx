// @vitest-environment jsdom
// The controller the sous-chef gets through CookControllerContext: state() and run() on the real Cook page (demo data).
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, expect, it, vi } from 'vitest'
import type { CookControllerApi } from '../lib/cookController'

const got: { c: CookControllerApi | null } = { c: null }
vi.mock('../components/SousChefSlot', async () => {
  const { useCookController } = await import('../lib/cookController')
  return { SousChefSlot: () => { got.c = useCookController(); return null } }
})
const { default: Cook } = await import('./Cook')

afterEach(() => { cleanup(); localStorage.clear() })
window.scrollTo = () => {}

async function open(url = '/recipe/demo-pongal/cook') {
  render(<MemoryRouter initialEntries={[url]}><Routes><Route path="/recipe/:id/cook" element={<Cook />} /></Routes></MemoryRouter>)
  fireEvent.click(await screen.findByText('Start cooking'))
  return got.c!
}

it('runs CookActions and reports CookState', async () => {
  const c = await open()
  expect(c.state()).toMatchObject({ recipe_id: 'demo-pongal', step_index: 0, step_count: 7, step_id: null, timers: [] })
  act(() => c.run({ type: 'goto_step', to: 'next' }))
  act(() => c.run({ type: 'timer', op: 'start', name: 'dal', minutes: 10 }))
  expect(c.state()).toMatchObject({ step_index: 1, step_id: 's1', timers: [{ name: 'dal', total_s: 600, running: true }] })
  act(() => c.run({ type: 'goto_step', to: 4 }))
  expect(c.state().timers).toHaveLength(1)                       // carried over
  expect(screen.getByText('dal')).toBeTruthy()
  act(() => c.run({ type: 'show', panel: 'ingredients' }))
  expect(document.querySelector('.cook-side.is-open')).toBeTruthy()
  act(() => c.run({ type: 'feedback', open: true }))
  expect(screen.getByRole('dialog', { name: 'Feedback' })).toBeTruthy()
  act(() => c.run({ type: 'alert', level: 'urgent', text: 'Turn the flame down' }))
  expect(screen.getByText('Turn the flame down')).toBeTruthy()
  act(() => c.run({ type: 'set_language', lang: 'hi' }))
  expect(c.state().lang).toBe('hi')
  act(() => c.run({ type: 'ask_paati_note', text: 'How much cardamom?' }))
  expect(screen.getByText('How much cardamom?')).toBeTruthy()
})

it('asks to continue or start over when there is saved progress', async () => {
  localStorage.setItem('andaaz-cook-demo-pongal', JSON.stringify({ v: 2, step: 3, allergic: true, stepAt: 0, notes: [],
    timers: [{ id: 'a', label: 'dal', durationMin: 10, startedAt: Date.now(), pausedAt: null, alerted: false, step_id: 's1', dish: null }] }))
  render(<MemoryRouter initialEntries={['/recipe/demo-pongal/cook']}><Routes><Route path="/recipe/:id/cook" element={<Cook />} /></Routes></MemoryRouter>)
  expect(await screen.findByText(/Continue from Step 3 · 1 timers/)).toBeTruthy()
  fireEvent.click(screen.getByText('Start over'))
  expect(JSON.parse(localStorage.getItem('andaaz-cook-demo-pongal')!)).toMatchObject({ step: 0, timers: [], allergic: null })
  fireEvent.click(screen.getByText('Start cooking'))
  expect(got.c!.state().step_index).toBe(0)
})

it('registers its UI tools while cooking; a tool reads its result back at once', async () => {
  const { callTool, listTools } = await import('../lib/uiTools')
  await open()
  expect(listTools().map((x) => x.name)).toEqual(expect.arrayContaining(['next_step', 'timer_start', 'show_panel', 'ask_recipe']))
  let r!: Awaited<ReturnType<typeof callTool>>
  await act(async () => { r = await callTool('next_step') })
  expect(r.text).toMatch(/^On step 1 of 7: /)
  await act(async () => { r = await callTool('timer_start', { name: 'dal', minutes: 10 }) })
  expect(r.text).toMatch(/^Timer "dal" running, (10:00|9:59) left of 10:00\.$/) // a second may pass on a busy machine
  await act(async () => { r = await callTool('show_panel', { panel: 'ingredients' }) })
  expect(document.querySelector('.cook-side.is-open')).toBeTruthy()
  await act(async () => { await callTool('show_panel', { panel: 'none' }) })
  expect(document.querySelector('.cook-side.is-open')).toBeNull()
  fireEvent.click(screen.getByRole('button', { name: /Ingredients/ })) // and by hand, open then closed
  expect(document.querySelector('.cook-side.is-open')).toBeTruthy()
  fireEvent.click(screen.getByRole('button', { name: /Ingredients/ }))
  expect(document.querySelector('.cook-side.is-open')).toBeNull()
  cleanup()
  expect(listTools().some((x) => x.name === 'next_step')).toBe(false)
})
