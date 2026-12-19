import { describe, expect, it } from 'vitest'
import { fresh, safeLink, type Note } from './notifications'

const n = (id: string, read = false): Note => ({ id, kind: 'k', title: 't', body: 'b', link: '/x', read })

describe('notifications', () => {
  it('toasts only unread notes newer than the last one shown', () => {
    expect(fresh([n('3'), n('2'), n('1', true)], '1').map((x) => x.id)).toEqual(['2', '3'])
    expect(fresh([n('2')], '2')).toEqual([])
    expect(fresh([n('2')], null).length).toBe(1)
  })
  it('opens only links inside the app', () => {
    expect(safeLink('/recipe/1')).toBe(true)
    for (const bad of ['//evil.com', 'https://evil.com', '/a:b', 'recipe/1', '/a\\b']) expect(safeLink(bad)).toBe(false)
  })
})
