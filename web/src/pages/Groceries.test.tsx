// @vitest-environment jsdom
// The groceries page in demo mode: connect, list, questions first, add, nothing is paid.
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, expect, it } from 'vitest'
import Groceries from './Groceries'

afterEach(() => { cleanup(); sessionStorage.clear() })

it('goes from connect to a filled cart, asking about the unclear item first', async () => {
  render(<MemoryRouter initialEntries={['/groceries?recipe=demo-pongal']}><Routes><Route path="/groceries" element={<Groceries />} /></Routes></MemoryRouter>)
  expect(screen.getByText(/never orders or pays/)).toBeTruthy()
  fireEvent.click(await screen.findByRole('button', { name: 'Connect Swiggy' }))
  fireEvent.click(await screen.findByText('Make my list'))
  fireEvent.click(await screen.findByText('Find products on Swiggy'))
  expect(await screen.findByText(/1 question first/)).toBeTruthy()
  expect(screen.getByText(/Add 1 items to my Swiggy cart/)).toBeTruthy()   // rice only: jaggery is unanswered
  fireEvent.click(screen.getByLabelText(/Demo Jaggery Block/))
  fireEvent.click(screen.getByText(/Add 2 items to my Swiggy cart/))
  expect(await screen.findByText('Open Swiggy to review and pay')).toBeTruthy()
  expect(screen.getByText(/does not order or pay/)).toBeTruthy()
})

it('without a recipe it says what to do', () => {
  render(<MemoryRouter initialEntries={['/groceries']}><Routes><Route path="/groceries" element={<Groceries />} /></Routes></MemoryRouter>)
  expect(screen.getByText(/choose Groceries/)).toBeTruthy()
})
