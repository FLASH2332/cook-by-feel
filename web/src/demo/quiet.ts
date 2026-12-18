// Demo of a video with no audible speech: amounts come from the camera, some steps have weak evidence.
import type { Recipe } from '../types'
import { amt, pongal } from './pongal'

export const quiet: Recipe = {
  ...pongal,
  id: 'demo-quiet',
  title: 'Sakkarai pongal (quiet video)',
  notices: ['no_speech'],
  questions: pongal.questions.map((q) => ({ ...q, status: 'open' as const, answer: null })),
  ingredients: pongal.ingredients.map((i) => {
    if (i.id === 'ghee') return { ...i, amount: amt({ phrase: 'konjam', phrase_key: 'a_little', min: 1, max: 2, unit: 'tbsp', source: 'code', frame_s: 140, confidence: 0.45 }) }
    if (i.id === 'jaggery') return { ...i, amount: amt({ phrase: '2 katori', phrase_key: 'katori', count: 2, source: 'code', frame_s: 95, confidence: 0 }) }
    if (i.id === 'rice') return { ...i, amount: { ...i.amount, source: 'video', quote: null, confidence: 0.7 } }
    return i
  }),
  steps: pongal.steps.map((s) => (s.id === 's3' ? { ...s, flags: ['quote_unverified'] } : s.id === 's5' ? { ...s, flags: ['bad_timestamp'] } : s)),
}
