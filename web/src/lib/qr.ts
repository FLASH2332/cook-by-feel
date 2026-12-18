// QR codes for printed cards and the share card. `uqr` (MIT, no dependencies) makes the matrix; drawing is ours.
// Scanning from paper or a screen needs black on white, a quiet zone of at least 4 modules, and modules big enough
// to print: the callers size the code in whole modules so edges stay sharp.
import { encode } from 'uqr'

export const QUIET_MODULES = 4

// Error correction M: about 15% of the code can be damaged (a fold, a splash of ghee) and it still scans.
export const qrMatrix = (text: string): boolean[][] => encode(text, { ecc: 'M', border: 0 }).data

// Where a recipe's cook-along lives on this site (hash routes, so any static host serves it).
export const cookAlongUrl = (id: string, loc: Pick<Location, 'origin' | 'pathname'> = location) =>
  `${loc.origin}${loc.pathname}#/recipe/${id}/cook`

// One SVG path for all dark modules, quiet zone included in the viewBox. Used on the print sheet, where SVG stays crisp.
export function qrSvgPath(m: boolean[][]): { d: string; size: number } {
  const q = QUIET_MODULES
  let d = ''
  m.forEach((row, y) => row.forEach((on, x) => { if (on) d += `M${x + q} ${y + q}h1v1h-1z` }))
  return { d, size: m.length + 2 * q }
}

// Black modules on a white square (quiet zone included) at (x, y); `module` px per module. Returns the square's side.
export function drawQr(ctx: CanvasRenderingContext2D, m: boolean[][], x: number, y: number, module: number): number {
  const side = (m.length + 2 * QUIET_MODULES) * module
  ctx.fillStyle = '#fff'
  ctx.fillRect(x, y, side, side)
  ctx.fillStyle = '#000'
  const o = QUIET_MODULES * module
  m.forEach((row, r) => row.forEach((on, c) => { if (on) ctx.fillRect(x + o + c * module, y + o + r * module, module, module) }))
  return side
}
