// Demo mode's stand-in for the model (no VITE_API_URL): one loop step by keyword, in the backend's reply shape,
// with tool calls put through the same time guard (by tool name) as the backend, so the sous-chef is demoable offline.
import { guardCall } from '../cookTools'
import type { Args } from '../uiTools'
import type { PaceStep } from './pace'
import type { Call, SousReply, SousRequest } from './types'

const SAY = {
  deadline: ['Noted: ready by {at}. I will warn you if we fall behind.', 'ठीक है: {at} तक तैयार। देर हुई तो बता दूँगी।', 'சரி: {at}க்குள் தயார். தாமதமானால் சொல்கிறேன்.'],
  burn: ['Turn the heat down now and keep stirring.', 'आँच अभी धीमी करें और चलाते रहें।', 'அடுப்பை இப்போதே குறைத்து, கிளறிக்கொண்டே இருங்கள்.'],
  amount: ['It is in the ingredients, as Paati measured it.', 'सामग्री में है, जैसे पाटी ने नापा।', 'பாட்டி அளந்தபடி பொருட்களில் உள்ளது.'],
  wait: ['Take your time. I am keeping an eye on the timers.', 'आराम से। टाइमर मैं देख रही हूँ।', 'அவசரம் இல்லை. டைமர்களை நான் பார்த்துக்கொள்கிறேன்.'],
  next: ['Next step is up.', 'अगला चरण सामने है।', 'அடுத்த படி வந்துவிட்டது.'],
}
const pick = (key: keyof typeof SAY, req: SousRequest) => SAY[key][{ en: 0, hi: 1, ta: 2 }[req.lang]]

export function demoAssist(req: SousRequest, steps: PaceStep[]): SousReply {
  const last = req.messages.at(-1)!
  const n = req.messages.length
  let text: string | null = null, wanted: [string, Args][] = []
  if (last.content.some((b) => 'toolResult' in b)) { // tools ran: confirm once, briefly
    const asked = req.messages.findLast((m) => m.role === 'user' && m.content.some((b) => 'text' in b))
    const words = asked?.content.map((b) => ('text' in b ? b.text : '')).join('\n').split('\n').at(-1)!.toLowerCase() ?? ''
    text = /done with|finished|move on|skip/.test(words) ? pick('next', req) : null
  } else {
    const said = last.content.map((b) => ('text' in b ? b.text : '')).join(' ').split('\n').at(-1)!.toLowerCase()
    const at = said.match(/\b(?:at|by)\s+(\d{1,2})(?::(\d\d))?\s*(am|pm)?/)
    if (at) {
      const h = Number(at[1]) % 12 + (at[3] === 'am' ? 0 : 12), d = new Date(Date.parse(req.state.now))
      d.setHours(h, Number(at[2] ?? 0), 0, 0)
      if (d.getTime() <= Date.parse(req.state.now)) d.setDate(d.getDate() + 1)
      text = pick('deadline', req).replace('{at}', d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }))
      wanted = [['set_deadline', { at: d.toISOString() }], ['replan', { reason: 'Timeline reworked for your deadline.' }]]
    } else if (/burn|smok|jal|जल|கருகு|தீய/.test(said)) text = pick('burn', req)
    else if (/how much|kitna|kitni|कितना|evvalavu|எவ்வளவு/.test(said)) {
      text = pick('amount', req)
      wanted = [['show_panel', { panel: 'ingredients' }]]
    } else if (/pause|hold on|ruko/.test(said)) wanted = [['timer_pause', {}]]
    else if (/skip|done with|finished|move on/.test(said)) wanted = [['next_step', {}], ['timer_start', {}]]
    else text = pick('wait', req)
  }
  const calls: Call[] = wanted.map(([name, input], k) => ({ id: `demo_${n}_${k}`, name, input }))
  const held = calls.flatMap((c) => { const v = guardCall(c.name, c.input, req.state, steps); return v && 'hold' in v ? [{ ...c, why: v.hold }] : [] })
  const notes = calls.flatMap((c) => { const v = guardCall(c.name, c.input, req.state, steps); return v && 'note' in v ? [v.note] : [] })
  const run = calls.filter((c) => !held.some((h) => h.id === c.id))
  return {
    message: { role: 'assistant', content: [...(text ? [{ text }] : []), ...calls.map((c) => ({ toolUse: { toolUseId: c.id, name: c.name, input: c.input } }))] },
    text: held.length ? null : text, calls: run, held, rejected: [], notes, warnings: [],
  }
}
