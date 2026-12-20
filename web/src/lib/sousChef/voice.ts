// What the sous-chef has said, so it never says the same thing twice in a row: alike text is not spoken again
// within a window (shorter for urgent alerts and direct replies), the model is told what was already said, and
// speech the microphone hears back (its own voice, or the step being read aloud) is recognised as an echo.

const words = (s: string) => new Set(s.toLowerCase().normalize('NFKC').replace(/[^\p{L}\p{M}\p{N}\s]/gu, ' ').split(/\s+/).filter(Boolean))

/** Share of the smaller text's words that are in the other one (1 = one says nothing the other doesn't). */
export function overlap(a: string, b: string): number {
  const x = words(a), y = words(b)
  const [small, big] = x.size <= y.size ? [x, y] : [y, x]
  if (!small.size) return 0
  return [...small].filter((w) => big.has(w)).length / small.size
}
const alike = (a: string, b: string) => {
  const x = words(a).size, y = words(b).size
  return overlap(a, b) >= 0.8 && Math.min(x, y) / Math.max(x, y) >= 0.6
}

export const REPEAT_MS = 5 * 60_000, URGENT_REPEAT_MS = 20_000, REPLY_REPEAT_MS = 20_000, ECHO_MS = 20_000
const KEEP_MS = 15 * 60_000
const WORD_MS = 600 // a long text is still being spoken long after it started
/** The same word, allowing for what a recogniser does to endings (Tamil and Hindi most of all). */
const same = (a: string, b: string) => {
  if (a === b) return true
  const n = Math.min(a.length, b.length)
  let k = 0
  while (k < n && a[k] === b[k]) k++
  return k >= 3 && k >= n * 0.7
}

export class Voice {
  private said: { text: string; at: number }[] = []
  private now: () => number
  constructor(now: () => number) { this.now = now }

  /** Whether `text` may be spoken now (nothing alike within `windowMs`); remembered if so. */
  allow(text: string, windowMs: number): boolean {
    const now = this.now()
    this.said = this.said.filter((x) => now - x.at < KEEP_MS)
    if (this.said.some((x) => now - x.at < windowMs && alike(x.text, text))) return false
    this.said.push({ text, at: now })
    return true
  }

  /** Something the app says that the sous-chef didn't (a step read aloud): only for echo detection. */
  heardSaid(text: string) { this.said.push({ text, at: this.now() }) }

  recent(n = 12) {
    const now = this.now()
    return this.said.slice(-n).map((x) => ({ text: x.text, ago_s: Math.round((now - x.at) / 1000) }))
  }

  /** The words heard while the phone was speaking that aren't the phone's own. `reading` is what the app reads aloud
   *  itself (the step). */
  foreign(heard: string, reading: string[] = []): string[] {
    const now = this.now()
    const mine = [...this.said.filter((x) => now - x.at < ECHO_MS + words(x.text).size * WORD_MS).map((x) => x.text), ...reading]
      .flatMap((t) => [...words(t)])
    return heard.split(/\s+/).filter((w) => { const k = [...words(w)][0]; return k && !mine.some((m) => same(k, m)) })
  }

  /** What the cook said in such a phrase, '' when it was only the phone's voice. */
  own(heard: string, reading: string[] = []): string {
    const left = this.foreign(heard, reading), n = heard.split(/\s+/).filter(Boolean).length
    // Mostly new words, or a short phrase with any: the cook, about the same thing. Else the phone, plus what is left.
    return left.length > n / 2 || (left.length && n <= 4) ? heard : left.join(' ')
  }
}
