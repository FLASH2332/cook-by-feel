// The cook-along's tools, generated from one table: what Cook.tsx can do, as UI tools (lib/uiTools.ts) for the
// sous-chef's model and the phone's fast path alike. Most are a CookAction run through the controller; each
// returns what happened, read back from the new state, so the model can observe it. Tools that move between
// steps or touch timers carry the time guard (sousChef/pace.ts), the twin of the backend's policy by tool name
// (backend/andaaz/pace.py tool_action / tool_conflict): keep the names in step.
import type { CookAction, CookState, Panel } from './cookActions'
import type { CookControllerApi } from './cookController'
import { conflict, targetTimer, type PaceStep } from './sousChef/pace'
import type { Args, InputSchema, Prop, UiTool, Verdict } from './uiTools'
import { camera, helpTopics, openCamera, openHelp } from './sousChef/help'
import type { Lang } from '../types'

const TIMER_OPS = ['start', 'pause', 'resume', 'reset', 'cancel', 'add_time'] as const
type TimerOp = (typeof TIMER_OPS)[number]
const PANELS: Panel[] = ['ingredients', 'swaps', 'timers', 'feedback', 'plan', 'none']

const NAME: Prop = { type: 'string', description: 'timer name, e.g. "rice"; default: the current step\'s timer' }
const STEP: Prop = { type: 'integer', minimum: 0, description: 'step number in cooking order; 0 is the ingredients list' }
const TIMER_HELP: Record<TimerOp, [string, Record<string, Prop>, string[]]> = {
  start: ['Start a timer (or restart a finished one). With no name and no minutes: the current step\'s timer for the recipe\'s time.',
    { name: NAME, minutes: { type: 'number', minimum: 0.25, maximum: 600 }, step: { ...STEP, minimum: 1 } }, []],
  pause: ['Pause a timer. Pausing does not stop the food cooking.', { name: NAME }, []],
  resume: ['Resume a paused timer.', { name: NAME }, []],
  reset: ['Start a timer again from its full length.', { name: NAME }, []],
  cancel: ['Remove a timer.', { name: NAME }, []],
  add_time: ['Add minutes to a timer (negative to shorten); on a finished timer, run it that many minutes more.',
    { name: NAME, minutes: { type: 'number', minimum: -600, maximum: 600 } }, ['minutes']],
}

const mmss = (s: number) => `${Math.floor(s / 60)}:${String(Math.round(s % 60)).padStart(2, '0')}`
const timerLine = (t: CookState['timers'][number]) =>
  `"${t.name}" ${t.done ? 'finished' : t.running ? `running, ${mmss(t.remaining_s)} left` : `paused, ${mmss(t.remaining_s)} left`} of ${mmss(t.total_s)}`
export const timersText = (s: CookState) => (s.timers.length ? `Timers: ${s.timers.map(timerLine).join('; ')}.` : 'No timers.')
export const whereText = (s: CookState) =>
  (s.step_index === 0 ? 'On the ingredients list.' : s.step_index > s.step_count ? 'Finished: the end screen.'
    : `On step ${s.step_index} of ${s.step_count}: ${s.step_text}${s.read_aloud ? ' (the app is reading it aloud)' : ''}`)

const schema = (properties: Record<string, Prop> = {}, required: string[] = []): InputSchema =>
  ({ type: 'object', properties, ...(required.length ? { required } : {}) })

interface Row {
  description: string
  props?: Record<string, Prop>
  required?: string[]
  /** The CookAction this tool stands for; steps in cooking order turn a step number into its id. */
  action?: (a: Args, steps: PaceStep[]) => CookAction
  /** What happened, read from the state after the action (or the whole tool, when there is no action). */
  run: (ui: CookControllerApi, a: Args, before: CookState) => string | Promise<string>
}

const timerRun = (op: TimerOp) => (ui: CookControllerApi, a: Args, before: CookState) => {
  const s = ui.state(), name = a.name as string | undefined
  const stepId = typeof a.step === 'number' ? ui.steps()[a.step - 1]?.id : undefined
  const t = targetTimer({ name, step_id: stepId }, s)
  if (op === 'cancel') return before.timers.length > s.timers.length ? `Timer cancelled. ${timersText(s)}` : `No such timer. ${timersText(s)}`
  if (!t) return op === 'start' ? 'No timer started: the recipe gives no time for this step; give minutes.' : `No such timer. ${timersText(s)}`
  return `Timer ${timerLine(t)}.`
}

const TABLE: Record<string, Row> = {
  get_state: { description: 'Where the cook is, their timers, the current local time, and the time facts (plan, serve time).',
    run: (ui) => JSON.stringify({ ...ui.state(), local_time: new Date().toString() }) },
  next_step: { description: 'Go to the next step.', action: () => ({ type: 'goto_step', to: 'next' }), run: (ui) => whereText(ui.state()) },
  previous_step: { description: 'Go back one step.', action: () => ({ type: 'goto_step', to: 'back' }), run: (ui) => whereText(ui.state()) },
  goto_step: { description: 'Go to a step by number.', props: { step: STEP }, required: ['step'],
    action: (a) => ({ type: 'goto_step', to: a.step as number }), run: (ui) => whereText(ui.state()) },
  read_step: { description: 'Read the current step aloud.', action: () => ({ type: 'read_step' }), run: () => 'Reading the step aloud.' },
  stop_speaking: { description: 'Stop speaking now.', action: () => ({ type: 'stop_speaking' }), run: () => 'Quiet.' },
  show_panel: { description: 'Open a panel: ingredients (the sidebar with every amount), swaps (substitutes), timers (a form for a new named timer), '
      + 'feedback (how did it turn out), plan (timeline); none closes it, the sidebar too.',
    props: { panel: { type: 'string', enum: PANELS } }, required: ['panel'],
    action: (a) => ({ type: 'show', panel: a.panel as Panel }), run: (_, a) => (a.panel === 'none' ? 'Panel closed.' : `${a.panel} panel open.`) },
  video: { description: 'The video clip for the current step: play, pause, or replay from the start of the step.',
    props: { op: { type: 'string', enum: ['play', 'pause', 'replay'] } }, required: ['op'],
    action: (a) => ({ type: 'video', op: a.op as 'play' }), run: (_, a) => `Video: ${a.op}.` },
  video_seek: { description: 'Play the recipe\'s video from a moment (seconds from the start of the whole video) to the end of that step.',
    props: { seconds: { type: 'number', minimum: 0 } }, required: ['seconds'], run: (ui, a) => ui.playVideo(a.seconds as number) },
  ...Object.fromEntries(TIMER_OPS.map((op): [string, Row] => [`timer_${op}`, {
    description: TIMER_HELP[op][0], props: TIMER_HELP[op][1], required: TIMER_HELP[op][2],
    action: (a, steps) => ({ type: 'timer', op, ...(a.name ? { name: a.name as string } : {}),
      ...(a.minutes !== undefined ? { minutes: a.minutes as number } : {}),
      ...(typeof a.step === 'number' && steps[a.step - 1] ? { step_id: steps[a.step - 1].id } : {}) }),
    run: timerRun(op),
  }])),
  timers_list: { description: 'List the timers and what is left on each.', run: (ui) => timersText(ui.state()) },
  set_language: { description: 'Change the app\'s language (and the voice).',
    props: { lang: { type: 'string', enum: ['en', 'hi', 'ta'] } }, required: ['lang'],
    action: (a) => ({ type: 'set_language', lang: a.lang as Lang }), run: (_, a) => `Language: ${a.lang}.` },
  add_note: { description: 'Keep a note or a question for the family (shown with the ingredients).',
    props: { text: { type: 'string' } }, required: ['text'],
    action: (a) => ({ type: 'ask_paati_note', text: a.text as string }), run: () => 'Note kept.' },
  replan: { description: 'Rework the rest of the timeline from now (when behind the plan or given a deadline).',
    props: { reason: { type: 'string' } }, action: (a) => ({ type: 'replan', reason: (a.reason as string) || 'cook asked' }),
    run: (ui) => { const s = ui.state(); return s.serve_at ? `Replanned; serve at ${s.serve_at}, projected ${s.projected_finish ?? 'on time'}.` : 'No plan to rework; noted.' } },
  show_pictures: { description: 'Show reference pictures of an ingredient or utensil (what it looks like).',
    props: { name: { type: 'string' } }, required: ['name'], run: (ui, a) => ui.pictures(a.name as string) },
  show_reference: { description: 'Open pictures or an embedded YouTube video on screen for a technique, utensil or ingredient ("how to use a pressure cooker", "what is tamarind").',
    props: { query: { type: 'string' }, kind: { type: 'string', enum: ['picture', 'video'] } }, required: ['query', 'kind'],
    run: (_, a) => { openHelp({ kind: 'reference', query: a.query as string, media: a.kind as 'picture' | 'video' }); return `Showing ${a.kind}s for "${a.query}" on screen.` } },
  show_how: { description: 'Open the "How do I do this?" sheet for the current step: pictures and videos of its utensil or technique.',
    run: (ui) => {
      const s = ui.state(), step = ui.steps().find((x) => x.id === s.step_id), topics = step ? helpTopics(step, ui.utensils?.() ?? []) : []
      if (!topics.length) return 'No step is open; use show_reference with what they asked about.'
      openHelp({ kind: 'reference', query: topics[0], topics })
      return `Opened, showing "${topics[0]}".`
    } },
  check_dish: { description: 'Open the "Check my dish" sheet, where the cook can take or choose a photo themself. To do it hands-free use open_camera.',
    run: () => { openHelp({ kind: 'check' }); return 'Opened. The cook takes a photo and sees the verdict on screen.' } },
  open_camera: { description: 'Turn on the camera in the "Check my dish" sheet, with a live view.', run: () => openCamera() },
  take_photo: { description: 'Take the photo with the open camera; it is compared with this step and the video\'s frame. Returns the verdict: tell the cook in a sentence.',
    run: () => camera.snap?.() ?? 'The camera is not on. Call open_camera first.' },
  close_camera: { description: 'Turn the camera off; the sheet and its result stay.',
    run: () => { if (!camera.snap) return 'The camera was not on.'; openHelp({ kind: 'check' }); return 'Camera off.' } },
  close_help: { description: 'Close the "How do I do this?" or "Check my dish" sheet (turns the camera off too).', run: () => { openHelp(null); return 'Closed.' } },
  find_swaps: { description: "The recipe's checked substitutes for an ingredient (with effect and allergens). Use when the cook is missing something.",
    props: { ingredient: { type: 'string' } }, required: ['ingredient'], run: (ui, a) => ui.swaps(a.ingredient as string) },
  ask_recipe: { description: 'Look up an answer in the recipe, what was said and the video (slower; use when the answer is not in your notes).',
    props: { question: { type: 'string' } }, required: ['question'], run: (ui, a) => ui.ask(a.question as string) },
  rescue: { description: 'The cook made a mistake (too salty, too sweet, too spicy, too runny, burnt, lumps, undercooked, bland...): get checked rescue options for this recipe, shown on screen. Say them briefly and tell them to taste and add little by little.',
    props: { problem: { type: 'string', description: 'what went wrong, in the cook\'s words' } }, required: ['problem'], run: (ui, a) => ui.rescue(a.problem as string) },
}

/** The time guard on a tool call: hold it, run it with a note, or nothing to say. */
export function guardCall(name: string, a: Args, s: CookState, steps: PaceStep[]): Verdict {
  const action = TABLE[name]?.action?.(a, steps)
  const v = action ? conflict(action, s, steps, s.lang) : null
  return !v ? null : v[0] === 'hold' ? { hold: v[1] } : { note: v[1] }
}

const GUARDED = /^(next_step|previous_step|goto_step|timer_)/

export function cookTools(ui: CookControllerApi): UiTool[] {
  return Object.entries(TABLE).map(([name, row]) => ({
    name, description: row.description, inputSchema: schema(row.props, row.required),
    ...(GUARDED.test(name) ? { guard: (a: Args) => guardCall(name, a, ui.state(), ui.steps()) } : {}),
    execute: (a: Args) => {
      const before = ui.state()
      if (row.action) ui.run(row.action(a, ui.steps()))
      return row.run(ui, a, before)
    },
  }))
}

/** A CookAction (from the fast path) as the tool call that does it. */
export function actionToCall(a: CookAction): { name: string; args: Args } {
  const drop = (o: Args) => Object.fromEntries(Object.entries(o).filter(([, v]) => v !== undefined))
  switch (a.type) {
    case 'goto_step': return a.to === 'next' ? { name: 'next_step', args: {} } : a.to === 'back' ? { name: 'previous_step', args: {} }
      : { name: 'goto_step', args: { step: a.to === 'first' ? 1 : a.to === 'ingredients' ? 0 : a.to } }
    case 'show': return a.panel === 'video' ? { name: 'video', args: { op: 'play' } } : { name: 'show_panel', args: { panel: a.panel } }
    case 'feedback': return { name: 'show_panel', args: { panel: 'feedback' } }
    case 'video': return { name: 'video', args: { op: a.op } }
    case 'timer': return { name: `timer_${a.op}`, args: drop({ name: a.name, minutes: a.minutes }) }
    case 'set_language': return { name: 'set_language', args: { lang: a.lang } }
    case 'replan': return { name: 'replan', args: { reason: a.reason } }
    case 'ask_paati_note': return { name: 'add_note', args: { text: a.text } }
    case 'say': return { name: 'alert', args: { level: 'info', text: a.text } }
    case 'alert': return { name: 'alert', args: { level: a.level, text: a.text } }
    default: return { name: a.type, args: {} }   // read_step, stop_speaking
  }
}
