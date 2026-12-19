// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { useRef, useState } from 'react'
import { afterEach, expect, it } from 'vitest'
import { useDismiss } from './useDismiss'

afterEach(cleanup)

function Pop() {
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)
  useDismiss(open, () => setOpen(false), box)
  return <div><div ref={box}><button onClick={() => setOpen(true)}>open</button>{open && <p>popover</p>}</div><span>outside</span></div>
}

it('closes on a tap outside and on Esc, but not on a tap inside', () => {
  render(<Pop />)
  fireEvent.click(screen.getByText('open'))
  fireEvent.pointerDown(screen.getByText('popover'))
  expect(screen.queryByText('popover')).not.toBeNull()
  fireEvent.pointerDown(screen.getByText('outside'))
  expect(screen.queryByText('popover')).toBeNull()
  fireEvent.click(screen.getByText('open'))
  fireEvent.keyDown(document, { key: 'Escape' })
  expect(screen.queryByText('popover')).toBeNull()
})
