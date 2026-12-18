// Time awareness for the sous-chef: pure functions over CookState. Twin of backend/andaaz/pace.py (keep in step):
// the backend guards the model's actions, this guards locally matched commands and drives the proactive alerts.
import type { CookAction, CookState } from '../cookActions'
import type { Lang, Step } from '../../types'

export type PaceStep = Pick<Step, 'id' | 'text_en' | 'duration_min' | 'cues'>

export const SOON_S = 60
export const OVERRUN_RATIO = 1.5, OVERRUN_MIN_S = 120
export const DEFAULT_STEP_S = 120
export const TOO_LONG = 2
const PASSIVE = /(pressure|cooker|whistles?|simmer|soak|ferment|marinat|boil|bake|steam|let it (sit|stand|rest)|\bdum\b|सीटी|कुकर|उबाल|भिगो|விசில்|குக்கர்|ஊற|கொதி)/i

const MESSAGES = {
  pause_cooking: ["Pausing the {name} timer won't stop the food cooking. Turn the heat off first, then say yes.",
    '{name} टाइमर रोकने से खाना पकना नहीं रुकेगा। पहले आँच बंद करें, फिर हाँ कहें।',
    '{name} டைமரை நிறுத்தினால் சமையல் நிற்காது. முதலில் அடுப்பை அணையுங்கள், பிறகு ஆமாம் சொல்லுங்கள்.'],
  leave_active: ['The {name} timer is still running and this step needs you. Stay with it, or say yes to move on.',
    '{name} टाइमर चल रहा है और इस चरण में आपकी ज़रूरत है। यहीं रहें, या आगे जाने के लिए हाँ कहें।',
    '{name} டைமர் ஓடுகிறது, இந்த படிக்கு நீங்கள் தேவை. இங்கேயே இருங்கள், அல்லது தொடர ஆமாம் சொல்லுங்கள்.'],
  keep_running: ["The {name} timer keeps running; I'll call you.",
    '{name} टाइमर चलता रहेगा; मैं बुला लूँगी।',
    '{name} டைமர் ஓடிக்கொண்டே இருக்கும்; நான் கூப்பிடுகிறேன்.'],
  skip_steps: ['That skips steps {first} to {last}. Say yes to skip them.',
    'इससे चरण {first} से {last} छूट जाएंगे। छोड़ना है तो हाँ कहें।',
    'இதனால் படி {first} முதல் {last} வரை விடுபடும். விட வேண்டுமானால் ஆமாம் சொல்லுங்கள்.'],
  past_serve: ['That runs about {late} min past your serve time. Say yes to do it anyway.',
    'इससे परोसने का समय लगभग {late} मिनट निकल जाएगा। फिर भी करना है तो हाँ कहें।',
    'இதனால் பரிமாறும் நேரத்தை சுமார் {late} நிமிடம் தாண்டும். அப்படியும் வேண்டுமானால் ஆமாம் சொல்லுங்கள்.'],
  too_long: ['Paati cooks this about {paati} min; {minutes} min may overcook it. Say yes to set it anyway.',
    'पाटी इसे लगभग {paati} मिनट पकाती हैं; {minutes} मिनट में ज़्यादा पक सकता है। फिर भी लगाना है तो हाँ कहें।',
    'பாட்டி இதை சுமார் {paati} நிமிடம் சமைக்கிறார்; {minutes} நிமிடம் அதிகமாகலாம். அப்படியும் வைக்க ஆமாம் சொல்லுங்கள்.'],
  unattended: ['The {name} timer has finished. Check it first.',
    '{name} टाइमर पूरा हो गया है। पहले उसे देखें।',
    '{name} டைமர் முடிந்துவிட்டது. முதலில் அதைப் பாருங்கள்.'],
} satisfies Record<string, [string, string, string]>

export const LANGS: Lang[] = ['en', 'hi', 'ta']

export function fill(template: string, values: Record<string, string | number>): string {
  return template.replace(/\{(\w+)\}/g, (_, k: string) => String(values[k]))
}
export const message = (key: keyof typeof MESSAGES, lang: Lang, values: Record<string, string | number> = {}) =>
  fill(MESSAGES[key][LANGS.indexOf(lang)], values)

export const when = (iso: string) => Date.parse(iso)

export const passive = (step: PaceStep | undefined) =>
  !!step && (step.cues.some((c) => c.kind === 'whistle') || PASSIVE.test(step.text_en))

const position = (s: CookState, steps: PaceStep[]) => steps.findIndex((x) => x.id === s.step_id)

/** Epoch ms: the state's own projection, else what is left of this step and every later one, and no earlier
 *  than the longest running timer. */
export function projectedFinish(s: CookState, steps: PaceStep[]): number {
  if (s.projected_finish) return when(s.projected_finish)
  let left = Math.max(0, (s.expected_step_s ?? 0) - s.on_step_s)
  for (const x of steps.slice(position(s, steps) + 1)) left += (x.duration_min ?? 0) * 60 || DEFAULT_STEP_S
  const timers = Math.max(0, ...s.timers.filter((t) => t.running && !t.done).map((t) => t.remaining_s))
  return when(s.now) + Math.max(left, timers) * 1000
}

export interface Facts {
  overrun_s: number
  overrun: boolean
  timers_soon: string[]
  timers_done: string[]
  unattended: string[]
  current_step_passive: boolean
  projected_finish: number
  late_by_s: number | null
}

export function facts(s: CookState, steps: PaceStep[]): Facts {
  const expected = s.expected_step_s, over = expected ? s.on_step_s - expected : 0
  const finish = projectedFinish(s, steps)
  return {
    overrun_s: Math.max(0, over),
    overrun: !!expected && s.on_step_s >= OVERRUN_RATIO * expected && over >= OVERRUN_MIN_S,
    timers_soon: s.timers.filter((t) => t.running && !t.done && t.remaining_s <= SOON_S).map((t) => t.name),
    timers_done: s.timers.filter((t) => t.done).map((t) => t.name),
    unattended: s.timers.filter((t) => t.done && t.step_id && t.step_id !== s.step_id).map((t) => t.name),
    current_step_passive: passive(steps.find((x) => x.id === s.step_id)),
    projected_finish: finish,
    late_by_s: s.serve_at ? Math.round((finish - when(s.serve_at)) / 1000) : null,
  }
}

type TimerAction = Extract<CookAction, { type: 'timer' }>

/** The timer an action means: by name, by step, the current step's, or the only running one. */
export function targetTimer(a: Pick<TimerAction, 'name' | 'step_id'>, s: CookState) {
  const name = a.name?.toLocaleLowerCase()
  if (name) return s.timers.find((t) => t.name.toLocaleLowerCase() === name) ?? s.timers.find((t) => t.name.toLocaleLowerCase().includes(name))
  const stepId = a.step_id ?? s.step_id
  const running = s.timers.filter((t) => t.running && !t.done)
  return s.timers.find((t) => t.step_id === stepId && !t.done) ?? (running.length === 1 ? running[0] : undefined)
}

/** goto_step's destination as a step_index (0 = ingredients step). */
export function targetIndex(to: Extract<CookAction, { type: 'goto_step' }>['to'], s: CookState): number {
  const index = to === 'next' ? s.step_index + 1 : to === 'back' ? s.step_index - 1 : to === 'first' ? 1 : to === 'ingredients' ? 0 : to
  return Math.max(0, Math.min(s.step_count, index))
}

export type Verdict = ['hold' | 'info', string] | null

/** 'hold' when time says no until the cook confirms; 'info' to run it with a note. */
export function conflict(a: CookAction, s: CookState, steps: PaceStep[], lang: Lang): Verdict {
  const byId = (id: string | null | undefined) => steps.find((x) => x.id === id)
  if (a.type === 'timer') {
    const t = targetTimer(a, s)
    if ((a.op === 'pause' || a.op === 'cancel' || a.op === 'reset') && t?.running && !t.done && t.step_id)
      return ['hold', message('pause_cooking', lang, { name: t.name })]
    if ((a.op === 'start' || a.op === 'add_time') && a.minutes) {
      const end = when(s.now) + (a.minutes * 60 + (a.op === 'add_time' && t ? t.remaining_s : 0)) * 1000
      if (s.serve_at && end > when(s.serve_at))
        return ['hold', message('past_serve', lang, { late: Math.max(1, Math.round((end - when(s.serve_at)) / 60_000)) })]
      const step = byId(a.step_id ?? s.step_id)
      if (a.op === 'start' && !a.name && step?.duration_min && a.minutes > TOO_LONG * step.duration_min)
        return ['hold', message('too_long', lang, { paati: step.duration_min, minutes: a.minutes })]
    }
  }
  if (a.type === 'goto_step') {
    const to = targetIndex(a.to, s), current = s.step_index
    if (to > current + 1) return ['hold', message('skip_steps', lang, { first: current + 1, last: to - 1 })]
    const mine = s.timers.find((t) => t.step_id === s.step_id && t.running && !t.done && t.remaining_s > SOON_S)
    if (to > current && mine)
      return passive(byId(s.step_id)) ? ['info', message('keep_running', lang, { name: mine.name })]
        : ['hold', message('leave_active', lang, { name: mine.name })]
  }
  return null
}

/** [actions to run, actions held for a yes]. Warnings and notes run first as alerts; a finished timer the cook
 *  walked away from is mentioned before anything else. */
export function guard(actions: CookAction[], s: CookState, steps: PaceStep[], lang: Lang): [CookAction[], CookAction[]] {
  const notes: CookAction[] = facts(s, steps).unattended.map((name) =>
    ({ type: 'alert', level: 'urgent', text: message('unattended', lang, { name }) }))
  const run: CookAction[] = [], held: CookAction[] = []
  for (const a of actions) {
    const v = conflict(a, s, steps, lang)
    if (v?.[0] === 'hold') { held.push(a); notes.push({ type: 'alert', level: 'warn', text: v[1] }); continue }
    if (v) notes.push({ type: 'alert', level: 'info', text: v[1] })
    run.push(a)
  }
  return [[...notes, ...run], held]
}
