// Demo mode's stand-in for the model (no VITE_API_URL): a few canned replies by keyword, put through the same
// time guard as the backend, so the sous-chef is demoable offline.
import type { CookAction } from '../cookActions'
import { guard, type PaceStep } from './pace'
import type { SousReply, SousRequest } from './types'

const SAY = {
  deadline: ['Noted: ready by {at}. I will warn you if we fall behind.', 'ठीक है: {at} तक तैयार। देर हुई तो बता दूँगी।', 'சரி: {at}க்குள் தயார். தாமதமானால் சொல்கிறேன்.'],
  burn: ['Turn the heat down now and keep stirring.', 'आँच अभी धीमी करें और चलाते रहें।', 'அடுப்பை இப்போதே குறைத்து, கிளறிக்கொண்டே இருங்கள்.'],
  amount: ['It is in the ingredients, as Paati measured it.', 'सामग्री में है, जैसे पाटी ने नापा।', 'பாட்டி அளந்தபடி பொருட்களில் உள்ளது.'],
  wait: ['Take your time. I am keeping an eye on the timers.', 'आराम से। टाइमर मैं देख रही हूँ।', 'அவசரம் இல்லை. டைமர்களை நான் பார்த்துக்கொள்கிறேன்.'],
}
const pick = (key: keyof typeof SAY, req: SousRequest) => SAY[key][{ en: 0, hi: 1, ta: 2 }[req.lang]]

export function demoAssist(req: SousRequest, steps: PaceStep[]): SousReply {
  const said = req.utterance.toLowerCase()
  let say = pick('wait', req), actions: CookAction[] = [], deadline_at: string | null = null
  const at = said.match(/\b(?:at|by)\s+(\d{1,2})(?::(\d\d))?\s*(am|pm)?/)
  if (at) {
    const h = Number(at[1]) % 12 + (at[3] === 'am' ? 0 : 12), d = new Date(Date.parse(req.state.now))
    d.setHours(h, Number(at[2] ?? 0), 0, 0)
    if (d.getTime() <= Date.parse(req.state.now)) d.setDate(d.getDate() + 1)
    deadline_at = d.toISOString()
    say = pick('deadline', req).replace('{at}', d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }))
    actions = [{ type: 'replan', reason: 'deadline' }]
  } else if (/burn|smok|jal|जल|கருகு|தீய/.test(said)) {
    say = pick('burn', req)
    actions = [{ type: 'alert', level: 'urgent', text: say }]
  } else if (/how much|kitna|kitni|कितना|evvalavu|எவ்வளவு/.test(said)) {
    say = pick('amount', req)
    actions = [{ type: 'show', panel: 'ingredients' }]
  } else if (/pause|hold on|ruko/.test(said)) {
    actions = [{ type: 'timer', op: 'pause' }]
  } else if (/skip|done with this|move on/.test(said)) {
    actions = [{ type: 'goto_step', to: 'next' }]
  }
  const [run, held] = guard(actions, req.state, steps, req.lang)
  return { say: held.length ? null : say, actions: run, held, deadline_at }
}
