import { afterEach, describe, expect, it, vi } from 'vitest'
import { call } from '../api'
import { devLogin, guestId } from './auth'

afterEach(() => { localStorage.clear(); vi.restoreAllMocks() })

describe('guest id', () => {
  it('is 32 hex characters and stays the same', () => {
    const id = guestId()
    expect(id).toMatch(/^[0-9a-f]{32}$/)
    expect(guestId()).toBe(id)
  })
  it('is replaced if the stored one is not valid', () => {
    localStorage.setItem('andaaz-guest', 'nope')
    expect(guestId()).toMatch(/^[0-9a-f]{32}$/)
  })
})

describe('call() headers', () => {
  const reply = (status: number, body: object = {}) =>
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response(JSON.stringify(body), { status }))
  const sent = (spy: ReturnType<typeof reply>) => (spy.mock.calls[0][1]!.headers as Record<string, string>)

  it('sends the guest id when nobody is signed in', async () => {
    const spy = reply(200)
    await call('GET', '/recipes')
    expect(sent(spy)['x-guest-id']).toBe(guestId())
    expect(sent(spy).authorization).toBeUndefined()
  })

  it('sends the token, not the guest id, once signed in', async () => {
    devLogin.set('cook@example.com')
    const spy = reply(200)
    await call('GET', '/recipes')
    expect(sent(spy).authorization).toBe('Bearer dev:cook@example.com')
    expect(sent(spy)['x-guest-id']).toBeUndefined()
  })

  it('asks a signed-in person to sign in again on a 401', async () => {
    devLogin.set('cook@example.com')
    const needed = vi.fn()
    window.addEventListener('andaaz-sign-in-needed', needed)
    reply(401, { error: 'Please sign in again' })
    await expect(call('POST', '/recipes')).rejects.toMatchObject({ status: 401, message: expect.stringContaining('sign in again') })
    expect(needed).toHaveBeenCalledOnce()
    window.removeEventListener('andaaz-sign-in-needed', needed)
  })

  it('shows a guest the server message on a 429', async () => {
    reply(429, { error: 'Guest limit reached for today. Sign in to keep going.' })
    await expect(call('POST', '/recipes')).rejects.toMatchObject({ status: 429, message: expect.stringContaining('Sign in') })
  })
})
