// Shared test data for the sous-chef tests (same recipe and clock as backend/tests/test_sous.py).
import type { CookState, TimerView } from '../cookActions'
import type { PaceStep } from './pace'
import type { Step } from '../../types'

const cue = (kind: 'whistle' | 'look', text_en: string, count: number | null = null) =>
  ({ kind, text_en, text_hi: '', text_ta: '', count })
export const STEPS: PaceStep[] = [
  { id: 's1', text_en: 'Wash the rice and dal, add water and pressure cook.', duration_min: 12, cues: [cue('whistle', '3 whistles', 3)] },
  { id: 's2', text_en: 'Melt the jaggery and stir it in.', duration_min: 5, cues: [cue('look', 'Thick and glossy')] },
  { id: 's3', text_en: 'Fry cashews in ghee.', duration_min: 2, cues: [] },
  { id: 's4', text_en: 'Pour ghee on top and serve warm.', duration_min: null, cues: [] },
]
export const NOW = '2026-12-18T12:30:00.000Z'

export const timer = (name: string, step_id: string | null, remaining_s: number, o: Partial<TimerView> = {}): TimerView =>
  ({ name, step_id, total_s: 600, remaining_s, running: true, done: false, ...o })
export const done = (name: string, step_id: string | null) => timer(name, step_id, 0, { running: false, done: true })

export const state = (o: Partial<CookState> = {}): CookState => ({
  recipe_id: 'r1', lang: 'en', step_index: 2, step_count: 4, step_id: 's2', step_text: '', dish: null, on_step_s: 60,
  expected_step_s: 300, timers: [], now: NOW, serve_at: null, projected_finish: null, behind_s: 0, ...o,
})

// The same steps as the full Step the controller hands out (start/end in Paati's video, all languages).
export const FULL_STEPS = STEPS.map((s, n) => ({ ...s, text_hi: '', text_ta: '', start_s: n * 10, end_s: n * 10 + 10,
  ingredient_ids: [], safety: [] })) as unknown as Step[]
