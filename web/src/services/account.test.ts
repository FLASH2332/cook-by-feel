import { afterEach, describe, expect, it, vi } from 'vitest'
import { captureOAuthReturn, onOAuthReturn } from './account'

const arrive = (search: string) => window.history.replaceState({}, '', `/${search}#/calendar`)
afterEach(() => arrive(''))

describe('OAuth returns', () => {
  it('hands a nylas return to the calendar feature, and cleans the address', () => {
    arrive('?code=abc&state=nylas.xyz')
    captureOAuthReturn()
    expect(window.location.search).toBe('')
    expect(window.location.hash).toBe('#/calendar')
    const handler = vi.fn()
    const stop = onOAuthReturn('nylas', handler)   // registered after the return: still delivered once
    expect(handler.mock.calls[0][0].get('code')).toBe('abc')
    stop()
  })

  it('delivers to a handler that was already registered, and not to another feature', () => {
    const nylas = vi.fn(), swiggy = vi.fn()
    onOAuthReturn('nylas', nylas); onOAuthReturn('swiggy', swiggy)
    arrive('?code=1&state=swiggy.q')
    captureOAuthReturn()
    onOAuthReturn('swiggy', swiggy)
    expect(swiggy).toHaveBeenCalledOnce()
    expect(nylas).not.toHaveBeenCalled()
  })

  it('leaves the login library its own return alone', () => {
    arrive('?code=abc&state=3f2a9c')
    captureOAuthReturn()
    expect(window.location.search).toBe('?code=abc&state=3f2a9c')
  })
})
