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
  names?: { hi?: string; ta?: string } // in Hindi and Tamil script (backend/andaaz/names.py)
  canonical: string | null
  category: string
  amount: Amount
  detail: string | null
  detail_frame_s: number | null
  detail_quote: string | null
  allergens: string[]
  role: string | null
  substitutes: Substitute[]
  role_tags: RoleTag[]
  nutrition: string[]   // general hints, not medical advice
}

export type RoleTag = 'flavour' | 'sweetness' | 'texture' | 'aroma' | 'colour' | 'health' | 'binding' | 'souring' | 'heat'

export interface Substitute {
  name: string
  why: string
  ratio_note: string | null
  changes: string | null
  for_allergy: boolean
  canonical: string | null
  allergens: string[]
  allergen_free_for: string[]
}

export interface Variant { name: string; why: string; changes: string[] }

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
  image_key?: string | null   // S3 key of a real video frame (backend only)
  imageUrl?: string           // presigned URL for that frame, added by GET /recipes/{id}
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
  variants: Variant[]
  dishes?: Dish[]           // only when the video makes more than one dish; older recipes lack it
  credits?: Credits         // older recipes lack it; see lib/credits.ts
}

export type Status = 'UPLOADING' | 'LIVE' | 'PROCESSING' | 'ASKING' | 'READY' | 'FAILED'

export interface RecipeState {
  status: Status
  stage: string
  progress: { done: number; total: number }
  recipe: Recipe | null
  videoUrl: string | null
  askLinks?: { questionId: string; token: string }[]
  sample?: boolean | null // only for the app's owner: is this recipe shown to everyone to try?
  canEdit?: boolean // false when the recipe is someone else's; absent in demo data
}

export interface LiveState {
  status: Status
  segmentsDone: number
  segmentsTotal: number
  question: Question | null   // the one to show the cook now, at most one at a time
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
export interface TimelineItem { step_id: string | null; label: string; start_at: string; end_at: string; kind: 'prep' | 'step'; note?: string | null }
export interface Plan { recipe: Recipe; shopping: ShoppingItem[]; timeline: TimelineItem[]; appliance?: Appliance }

export interface ChatAnswer { answer: string; citations: { start_s: number; end_s: number }[]; safety: string[] }

export interface FamilyMeasure { name: string; ml: number; status: 'proposed' | 'accepted' | 'rejected'; source: string }

export type Appliance = 'pressure_cooker' | 'open_pot' | 'electric_cooker' | 'instant_pot'
// Recipe library and pantry from a photo (stretch).
export interface LibraryItem {
  id: string; title: string | null; status: Status; servings: number | null; created_at: string; demo: boolean
}
export interface PantryItem { name: string; local_name: string | null; canonical: string; confidence: 'sure' | 'likely' | 'unsure' }
export interface PantryMatch { recipeId: string; title: string; coverage: number; missing: string[] }
export interface PantryVariation { title: string; why: string; uses: string[]; flagged: boolean; outside: string[] }
export interface PantryResult { found: PantryItem[]; matches: PantryMatch[]; variations: PantryVariation[] }
// Several dishes in one video, and cooking them together with a crew (andaaz/dishes.py, andaaz/together.py).
export interface Dish { id: string; title: string; step_ids: string[]; ingredient_ids: string[] }
export interface CrewMember { name: string; beginner?: boolean }
export interface TogetherItem {
  step_id: string; dish_id: string; dish: string; label: string; helper: string
  start_at: string; end_at: string; minutes: number; passive: boolean
}
export interface TogetherPlan {
  timeline: TogetherItem[]
  perHelper: Record<string, TogetherItem[]>
  dishes: { id: string; title: string; ready_at: string }[]
  start_at: string
  notices: string[]
}
export interface TogetherRequest { serveAt: string; crew: CrewMember[]; recipeIds?: string[]; servings?: number }
// Your version over the cook's (backend/andaaz/edits.py) and adjustments learned from feedback (andaaz/feedback.py).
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
// Cook together v2 (andaaz/together.py): waiting steps split into parts, burners and cookers, prep ahead,
// warnings. Declaration merging adds these fields to TogetherItem / TogetherPlan / TogetherRequest above.
export type Resource = 'burner' | 'cooker'
export interface Equipment { burners: number; cookers: number }
export interface TogetherTimer { name: string; minutes: number }
export interface TogetherItem {
  id: string                    // unique: `${dish_id}:${step_id}:${part index}`
  what: string                  // the label without the dish
  kind: 'step' | 'start' | 'wait' | 'finish' | 'prep'
  split_of: string | null       // the recipe step this part was split from
  resource: Resource[]
  timer: TogetherTimer | null   // passive parts
  safety: boolean
  for_step?: string             // prep: the step it must be ready for, `lead_min` before
  lead_min?: number
}
export interface TogetherPlan { serve_at: string; equipment: Equipment; crew: CrewMember[]; warnings: string[] }
export interface TogetherRequest { equipment?: Partial<Equipment> }

// Upload limits from GET /config, and pictures from GET /references (Wikimedia Commons, with attribution).
export interface UploadLimits { maxVideoMinutes: number; maxUploadMb: number }
export interface Reference { title: string; thumb: string; url: string; license: string; author: string }
// Filled by the pipeline when PREFETCH_REFERENCES=on: lowercase name -> pictures.
export interface Recipe { references?: Record<string, Reference[]> }
// Cook several recipes at once (lib/cookMany.ts): a merged step remembers its own recipe, video and waiting timer.
export interface StepSource {
  recipe_id: string; step_id: string; video_url: string | null
  dish: string                                            // "Dal", or "Dal + Sabzi" for a prep done for both
  wait?: { name: string; minutes: number; follow: string } // starts when this step is done; `follow` is what to do when it ends
}
export interface Step { src?: StepSource }

// Mistake rescue (POST /recipes/{id}/rescue): checked options from a rule table, worded by the model.
export interface RescueOption { id: string; text: string; why: string; caution: string; suits: string; needs_stove: boolean; minutes: number | null }
export interface RescueResult {
  problems: { id: string; label: string }[]
  options: RescueOption[]
  filtered: { id: string; do: string; why: string }[]   // left out because they use an allergen of this recipe
  note: string          // taste and add little by little
  disclosure: string    // a suggestion, not from the cook's video
  safety: string[]
}
// Who made the recipe, set by code (backend andaaz/credits.py), never by the model.
export interface Credits {
  cook: string | null
  recorded_on: string | null      // YYYY-MM-DD
  translated_by: string | null
  edited_by: string[]
  source: 'video' | 'live' | 'seed'
  edits: number                   // active edits of yours
  confirmed: number               // amounts the cook confirmed when asked
}
