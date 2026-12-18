import { describe, expect, it } from 'vitest'
import { cookAlongUrl, QUIET_MODULES, qrMatrix, qrSvgPath } from './qr'

// The 15 format-information bits sit beside the top-left finder; their top two bits (after un-masking) are the
// error-correction level: L=01, M=00, Q=11, H=10.
function eccBits(m: boolean[][]): number {
  const at = (x: number, y: number) => (m[y][x] ? 1 : 0)
  let bits = 0
  for (let i = 0; i <= 5; i++) bits |= at(8, i) << i
  bits |= at(8, 7) << 6 | at(8, 8) << 7 | at(7, 8) << 8
  for (let i = 9; i <= 14; i++) bits |= at(14 - i, 8) << i
  return ((bits ^ 0x5412) >> 13) & 3
}

describe('qrMatrix', () => {
  const url = 'https://andaaz.example.com/#/recipe/0123456789abcdef0123456789abcdef/cook'
  it('is stable and square, with the finder patterns in three corners', () => {
    const m = qrMatrix(url)
    expect(qrMatrix(url)).toEqual(m)
    expect(m.length).toBe(m[0].length)
    expect((m.length - 17) % 4).toBe(0)                      // 21 + 4 × (version − 1)
    for (const [x, y] of [[0, 0], [m.length - 7, 0], [0, m.length - 7]]) {
      expect(m[y][x] && m[y + 6][x + 6] && m[y][x + 6] && m[y + 6][x]).toBe(true)  // the finder's black ring
      expect(m[y + 1][x + 1]).toBe(false)
      expect(m[y + 3][x + 3]).toBe(true)
    }
  })
  it('a 73-character link fits in version 5 (37 modules) at level M', () => {
    expect(qrMatrix(url).length).toBe(37)
  })
  it('uses error correction level M', () => {
    expect(eccBits(qrMatrix(url))).toBe(0)
    expect(eccBits(qrMatrix('hello'))).toBe(0)
  })
})

describe('qrSvgPath', () => {
  it('leaves the quiet zone around the modules', () => {
    const m = qrMatrix('hello')
    const { d, size } = qrSvgPath(m)
    expect(size).toBe(m.length + 2 * QUIET_MODULES)
    expect(d.startsWith(`M${QUIET_MODULES} ${QUIET_MODULES}h1v1h-1z`)).toBe(true) // top-left finder corner is dark
    expect(QUIET_MODULES).toBeGreaterThanOrEqual(4)
  })
})

describe('cookAlongUrl', () => {
  it('points at the cook-along route of this site', () => {
    expect(cookAlongUrl('abc', { origin: 'https://x.example', pathname: '/andaaz/' })).toBe('https://x.example/andaaz/#/recipe/abc/cook')
  })
})
