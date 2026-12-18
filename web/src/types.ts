// Mirrors backend/andaaz/schema.py. Keep the two in step.

export type Source = 'video' | 'speech' | 'screen' | 'paati' | 'family' | 'code' | 'you'
export type CueKind = 'look' | 'sound' | 'smell' | 'touch' | 'whistle' | 'time'
export type QuestionKind = 'amount' | 'to_taste' | 'time' | 'cue' | 'detail'
export type Lang = 'en' | 'hi' | 'ta'

export interface Amount {
  phrase: string | null
  phrase_key: string | null
  count: number | null
  min: number | null
  max: number | null
  unit: string | null
  frame_s: number | null
  quote: string | null
  source: Source
  confirmed: boolean
  to_taste: boolean
  metric_min: number | null
  metric_max: number | null
  metric_unit: 'g' | 'ml' | null
  confidence: number
}

export interface Ingredient {
  id: string
  name: string
  local_names: string[]
  canonical: string | null
  category: string
  amount: Amount
  detail: string | null
  detail_frame_s: number | null
  detail_quote: string | null
  allergens: string[]
  role: string | null
}

export interface Utensil { id: string; name: string; frame_s: number | null }

export interface Cue { kind: CueKind; text_en: string; text_hi: string; text_ta: string; count: number | null }

export interface Step {
  id: string
  text_en: string
  text_hi: string
  text_ta: string
  start_s: number
  end_s: number
  quote: string | null
  ingredient_ids: string[]
  duration_min: number | null
  duration_source: 'said' | 'video' | null
  cues: Cue[]
  flags: string[]
  safety: string[]
}

export interface Question {
  id: string
  kind: QuestionKind
  ingredient_id: string | null
  step_id: string | null
  phase: 'live' | 'after'
  text_en: string
  text_hi: string
  text_ta: string
  status: 'open' | 'asked' | 'answered' | 'skipped'
  answer: string | null
}

export interface PrepAhead { id: string; text_en: string; lead_min: number; step_id: string | null }

export interface Recipe {
  id: string
  title: string
  servings: number
  duration_s: number
  ingredients: Ingredient[]
  steps: Step[]
  questions: Question[]
  notices: string[]
  utensils: Utensil[]
  prep_ahead: PrepAhead[]
  screen_text: { t_s: number; text: string }[]
  allergens: { allergen: string; ingredient_ids: string[] }[]
  mode: 'upload' | 'live'
  demo: boolean
}

export type Status = 'UPLOADING' | 'LIVE' | 'PROCESSING' | 'ASKING' | 'READY' | 'FAILED'

export interface RecipeState {
  status: Status
  stage: string
  progress: { done: number; total: number }
  recipe: Recipe | null
  videoUrl: string | null
  askLinks?: { questionId: string; token: string }[]
}

export interface LiveState {
  status: Status
  segmentsDone: number
  segmentsTotal: number
  question: Question | null   // the one to show Paati now, at most one at a time
  queued: number
  answered: number
}

export interface AskView {
  question: Question
  recipeTitle: string
  clipUrl: string | null
  start_s: number
  end_s: number
}

export interface Festival { id: string; name: string; date: string; defaultServings: number; dishes: string[] }

export interface ShoppingItem { name: string; amount: string; metric: string | null; ingredient_ids: string[] }
export interface TimelineItem { step_id: string | null; label: string; start_at: string; end_at: string; kind: 'prep' | 'step' }
export interface Plan { recipe: Recipe; shopping: ShoppingItem[]; timeline: TimelineItem[] }

export interface ChatAnswer { answer: string; citations: { start_s: number; end_s: number }[]; safety: string[] }

export interface FamilyMeasure { name: string; ml: number; status: 'proposed' | 'accepted' | 'rejected'; source: string }

// Your version over Paati's (backend/andaaz/edits.py) and adjustments learned from feedback (andaaz/feedback.py).
// Fields the read-time layer adds; the components cast to these.
export interface YourMark { id: string; original: unknown }
export interface Note { id: string; text: string }
export interface Adjusted { pct: number; ids: string[] }
export type YourAmount = Amount & { adjusted?: Adjusted }
export type YourIngredient = Ingredient & { amount: YourAmount; yours?: { amount?: { id: string; original: Amount } }; note?: Note }
export type YourStep = Step & { yours?: Partial<Record<'text_en' | 'text_hi' | 'text_ta', { id: string; original: string }>>; note?: Note; adjusted?: Adjusted }
export type EditChange =
  | { target: 'step'; id: string; field: 'text_en' | 'text_hi' | 'text_ta'; value: string }
  | { target: 'ingredient'; id: string; field: 'amount'; value: { min: number; max: number; unit: string } }
  | { target: 'note'; id: string; field: 'text'; value: string }
export type Aspect = 'too_sweet' | 'not_sweet' | 'too_salty' | 'bland' | 'too_thick' | 'too_thin' | 'undercooked' | 'overcooked'
export interface Adjustment {
  id: string
  recipe_id: string
  recipe_title: string
  aspect: Aspect
  group: 'sweetener' | 'salt' | 'liquid' | 'time'
  target_ids: string[]
  names: string[]
  pct: number
  reason: string
  status: 'proposed' | 'accepted' | 'rejected' | 'expired'
  created_at: string
  expires_at: string
}
