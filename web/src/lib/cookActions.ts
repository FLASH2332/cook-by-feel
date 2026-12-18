// Contract between the sous-chef agent (lib/sousChef/*, backend POST /recipes/{id}/assist) and the
// cook-along UI (pages/Cook.tsx). The agent only ever proposes CookActions; the UI validates and runs them.
import type { Lang } from '../types'

export type Panel = 'ingredients' | 'swaps' | 'video' | 'timers' | 'feedback' | 'plan' | 'none'

export type CookAction =
  | { type: 'goto_step'; to: number | 'next' | 'back' | 'first' | 'ingredients' } // 0 = ingredients step
  | { type: 'read_step' }                                      // read the current step aloud
  | { type: 'stop_speaking' }
  | { type: 'show'; panel: Panel }                             // open a panel / sidebar section
  | { type: 'video'; op: 'play' | 'pause' | 'replay' }         // the current step's clip from Paati's video
  | { type: 'timer'; op: 'start' | 'pause' | 'resume' | 'reset' | 'cancel' | 'add_time'
      name?: string                                            // named timers; default: the current step's
      minutes?: number                                         // start: length (default: step duration); add_time: delta
      step_id?: string }
  | { type: 'set_language'; lang: Lang }
  | { type: 'say'; text: string }                              // speak (and show) a short reply
  | { type: 'alert'; level: 'info' | 'warn' | 'urgent'; text: string } // on-screen (+ spoken for warn/urgent)
  | { type: 'feedback'; open: true }                           // open "How did it turn out?" any time
  | { type: 'replan'; reason: string }                         // recompute the remaining timeline from now
  | { type: 'ask_paati_note'; text: string }                   // keep a note/question for the family

export interface TimerView {
  name: string
  step_id: string | null
  total_s: number
  remaining_s: number
  running: boolean
  done: boolean
}

// What the agent may know about the cook right now. Times are seconds; clock times ISO strings.
export interface CookState {
  recipe_id: string
  lang: Lang
  step_index: number            // 0 = ingredients step, 1..n = recipe steps
  step_count: number
  step_id: string | null
  step_text: string | null
  dish: string | null           // multi-dish / cooking together: which dish this step is for
  on_step_s: number             // how long the cook has been on this step
  expected_step_s: number | null // from Paati's video / plan
  timers: TimerView[]
  now: string
  serve_at: string | null       // from a plan, if any
  projected_finish: string | null // code's estimate if the cook keeps this pace
  behind_s: number              // > 0: behind the plan
}

export interface AssistReply {
  say: string | null            // short spoken reply
  actions: CookAction[]
}

// The UI side: Cook.tsx implements this; the sous-chef calls it.
export interface CookController {
  state(): CookState
  run(action: CookAction): void
}
