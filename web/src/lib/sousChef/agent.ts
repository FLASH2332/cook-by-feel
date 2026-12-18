// The sous-chef's loop on the phone. It hears the cook, runs obvious commands at once (fast path, checked by
// pace.guard), sends the rest to the model when addressed, and watches the clock every second to speak up:
// a timer about to end, a finished timer the cook walked away from, a step taking much longer than Paati's,
// the serve time slipping. It never moves the cook to another step on its own; it suggests.
import type { CookAction, CookController, CookState } from '../cookActions'
import type { Lang } from '../../types'
import { textIn } from '../i18n'
import { addressed, matchFast, yesNo } from './fastPath'
import { facts, fill, guard, message, type PaceStep } from './pace'
import type { SousReply, SousRequest, Turn } from './types'

export type Level = 'info' | 'warn' | 'urgent'
export interface Entry { id: number; who: 'you' | 'chef' | 'alert'; text: string; level?: Level; ignored?: boolean }

export interface AgentDeps {
  controller: () => CookController
  steps: () => PaceStep[]
  assist: (req: SousRequest) => Promise<SousReply>
  dish?: string | null
  now?: () => number
  onChange?: () => void
}

const P = {
  soon: ['{name} timer: one minute left.', '{name} टाइमर: एक मिनट बचा है।', '{name} டைமர்: இன்னும் ஒரு நிமிடம்.'],
  overrunCue: ["Take your time. Paati waits till: {cue}. Say next when it looks like that.",
    "आराम से। पाटी तब तक रुकती हैं: {cue}। ऐसा दिखे तो 'आगे' कहें।",
    "அவசரம் இல்லை. பாட்டி இது வரை காத்திருப்பார்: {cue}. அப்படி ஆனதும் 'அடுத்து' சொல்லுங்கள்."],
  overrun: ["Still on this step? Take your time; say next when you're ready, or ask me.",
    "अभी इसी चरण पर हैं? आराम से; तैयार हों तो 'आगे' कहें, या मुझसे पूछें।",
    "இன்னும் இந்த படியிலா? அவசரம் இல்லை; தயாரானதும் 'அடுத்து' சொல்லுங்கள், அல்லது என்னிடம் கேளுங்கள்."],
  late: ["At this pace you'll be about {late} min past serve time. Say replan and I'll rework the rest.",
    "इस रफ़्तार से परोसने में लगभग {late} मिनट देर होगी। 'replan' कहें, मैं बाकी फिर से बना दूँगी।",
    "இந்த வேகத்தில் பரிமாற சுமார் {late} நிமிடம் தாமதமாகும். 'replan' சொல்லுங்கள், மீதியை மாற்றுகிறேன்."],
  deadline: ['{min} min to serve time.', 'परोसने में {min} मिनट बाकी।', 'பரிமாற இன்னும் {min} நிமிடம்.'],
  dropped: ["OK, I'll leave it.", 'ठीक है, रहने देते हैं।', 'சரி, விட்டுவிடுகிறேன்.'],
  offline: ["I couldn't reach the helper just now. Say it again, or use the buttons.",
    'अभी मदद नहीं मिल पाई। फिर से कहें, या बटन इस्तेमाल करें।',
    'இப்போது உதவியை அடைய முடியவில்லை. மறுபடியும் சொல்லுங்கள், அல்லது பொத்தான்களைப் பயன்படுத்துங்கள்.'],
} satisfies Record<string, [string, string, string]>
const say = (key: keyof typeof P, lang: Lang, values: Record<string, string | number> = {}) =>
  fill(P[key][{ en: 0, hi: 1, ta: 2 }[lang]], values)

// How often each kind of proactive alert may repeat. GAP_MS spaces any two non-urgent ones.
export const COOLDOWN: Record<string, { every: number; max: number }> = {
  soon: { every: Infinity, max: 1 }, unattended: { every: 120_000, max: 3 }, overrun: { every: Infinity, max: 1 },
  late: { every: 600_000, max: 3 }, deadline: { every: Infinity, max: 1 },
}
export const GAP_MS = 30_000
export const HOLD_MS = 90_000
const HISTORY = 6, LOG = 20, LATE_GRACE_S = 300, DEADLINE_WARN_S = 600

export class SousChef {
  log: Entry[] = []
  held: { actions: CookAction[]; at: number } | null = null
  deadline: string | null = null
  busy = false
  private deps: AgentDeps
  private history: Turn[] = []
  private fired = new Map<string, { at: number; count: number }>()
  private lastProactive = -Infinity
  private seq = 0

  constructor(deps: AgentDeps) { this.deps = deps }

  private now = () => (this.deps.now ?? Date.now)()
  private changed() { this.deps.onChange?.() }
  private add(e: Omit<Entry, 'id'>) {
    this.log = [...this.log, { ...e, id: ++this.seq }].slice(-LOG)
    this.changed()
  }

  /** The cook's state, with a deadline they mentioned standing in for a missing serve time. */
  state(): CookState {
    const s = this.deps.controller().state()
    return s.serve_at || !this.deadline ? s : { ...s, serve_at: this.deadline }
  }

  private run(a: CookAction) {
    this.deps.controller().run(a)
    if (a.type === 'say') this.add({ who: 'chef', text: a.text })
    if (a.type === 'alert') this.add({ who: 'alert', text: a.text, level: a.level })
  }

  /** Locally matched commands: time can hold them back (pace.guard), exactly like the backend does for the model. */
  private runChecked(actions: CookAction[]) {
    const s = this.state()
    const [run, held] = guard(actions, s, this.deps.steps(), s.lang)
    run.forEach((a) => this.run(a))
    this.held = held.length ? { actions: held, at: this.now() } : null
    this.changed()
  }

  confirm() {
    const held = this.held
    this.held = null
    held?.actions.forEach((a) => this.run(a))
    this.changed()
  }

  dismiss() {
    this.held = null
    this.run({ type: 'say', text: say('dropped', this.state().lang) })
  }

  /** A final transcript. `direct` (push-to-talk, typed) always counts as addressed. */
  async hear(said: string, direct = false) {
    const utterance = said.trim()
    if (!utterance) return
    const s = this.state()
    if (this.held && this.now() - this.held.at > HOLD_MS) this.held = null
    const answer = this.held ? yesNo(utterance) : null
    if (answer !== null) {
      this.add({ who: 'you', text: utterance })
      return answer ? this.confirm() : this.dismiss()
    }
    const fast = matchFast(utterance)
    if (!fast && !direct && !addressed(utterance)) return this.add({ who: 'you', text: utterance, ignored: true })
    this.add({ who: 'you', text: utterance })
    if (fast) return this.runChecked(fast)

    this.busy = true
    this.changed()
    try {
      const reply = await this.deps.assist({ utterance, lang: s.lang, state: s, history: this.history,
        dish: this.deps.dish ?? null, localNow: localIso(this.now()) })
      if (reply.deadline_at) this.deadline = reply.deadline_at
      if (reply.say) this.run({ type: 'say', text: reply.say })
      reply.actions.forEach((a) => this.run(a))
      this.held = reply.held.length ? { actions: reply.held, at: this.now() } : null
      this.history = [...this.history, { cook: utterance, chef: reply.say }].slice(-HISTORY)
    } catch {
      this.run({ type: 'alert', level: 'info', text: say('offline', s.lang) })
    } finally {
      this.busy = false
      this.changed()
    }
  }

  /** Every second: at most one proactive alert, each kind on its own cooldown, non-urgent ones GAP_MS apart. */
  tick() {
    const s = this.state(), f = facts(s, this.deps.steps()), lang = s.lang
    const step = this.deps.steps().find((x) => x.id === s.step_id)
    const candidates: [string, string, CookAction][] = [
      ...f.unattended.map((name): [string, string, CookAction] =>
        ['unattended', name, { type: 'alert', level: 'urgent', text: message('unattended', lang, { name }) }]),
      ...f.timers_soon.map((name): [string, string, CookAction] =>
        ['soon', name, { type: 'alert', level: 'warn', text: say('soon', lang, { name }) }]),
    ]
    if (s.serve_at && s.step_index <= s.step_count) {
      const left = (Date.parse(s.serve_at) - Date.parse(s.now)) / 1000
      if (left > 0 && left <= DEADLINE_WARN_S)
        candidates.push(['deadline', s.serve_at, { type: 'alert', level: 'warn', text: say('deadline', lang, { min: Math.ceil(left / 60) }) }])
    }
    if (f.late_by_s !== null && f.late_by_s > LATE_GRACE_S)
      candidates.push(['late', '', { type: 'alert', level: 'warn', text: say('late', lang, { late: Math.round(f.late_by_s / 60) }) }])
    if (f.overrun && s.step_id) {
      const cue = step?.cues.find((c) => c.kind !== 'whistle')
      candidates.push(['overrun', s.step_id, { type: 'say', text: cue ? say('overrunCue', lang, { cue: textIn(cue, lang) }) : say('overrun', lang) }])
    }
    const now = this.now()
    for (const [kind, id, action] of candidates) {
      const key = `${kind}:${id}`, seen = this.fired.get(key), rule = COOLDOWN[kind]
      if (seen && (seen.count >= rule.max || now - seen.at < rule.every)) continue
      const urgent = action.type === 'alert' && action.level === 'urgent'
      if (!urgent && (this.busy || now - this.lastProactive < GAP_MS)) continue
      this.fired.set(key, { at: now, count: (seen?.count ?? 0) + 1 })
      this.lastProactive = now
      this.run(action)
      return
    }
  }
}

/** Local time with its UTC offset, e.g. 2026-12-18T18:00:00+05:30. */
export function localIso(ms: number): string {
  const d = new Date(ms), off = -d.getTimezoneOffset(), pad = (n: number) => String(Math.floor(Math.abs(n))).padStart(2, '0')
  const local = new Date(ms + off * 60_000).toISOString().slice(0, 19)
  return `${local}${off >= 0 ? '+' : '-'}${pad(off / 60)}:${pad(off % 60)}`
}
