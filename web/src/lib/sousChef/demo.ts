// Demo mode's stand-in for the model (no VITE_API_URL): one loop step by keyword, in the backend's reply shape,
// with tool calls put through the same time guard (by tool name) as the backend, so the sous-chef is demoable offline.
import { guardCall } from '../cookTools'
import type { Args } from '../uiTools'
import type { PaceStep } from './pace'
import type { Call, SousReply, SousRequest } from './types'

const SAY = {
  deadline: ['Noted: ready by {at}. I will warn you if we fall behind.', 'ठीक है: {at} तक तैयार। देर हुई तो बता दूँगी।', 'சரி: {at}க்குள் தயார். தாமதமானால் சொல்கிறேன்.'],
  burn: ['Turn the heat down now and keep stirring.', 'आँच अभी धीमी करें और चलाते रहें।', 'அடுப்பை இப்போதே குறைத்து, கிளறிக்கொண்டே இருங்கள்.'],
  amount: ['It is in the ingredients, as measured in the video.', 'सामग्री में है, जैसे वीडियो में नापा।', 'வீடியோவில் அளந்தபடி பொருட்களில் உள்ளது.'],
  wait: ['Take your time. I am keeping an eye on the timers.', 'आराम से। टाइमर मैं देख रही हूँ।', 'அவசரம் இல்லை. டைமர்களை நான் பார்த்துக்கொள்கிறேன்.'],
  eggs: ['Started a 10 minute eggs timer. Most websites say 9 to 12 minutes for hard-boiled; this is an estimate (demo).', 'अंडे का 10 मिनट का टाइमर लगाया। ज़्यादातर साइटें 9 से 12 मिनट कहती हैं (डेमो)।', 'முட்டைக்கு 10 நிமிட டைமர் வைத்தேன். பெரும்பாலான தளங்கள் 9 முதல் 12 நிமிடம் என்கின்றன (டெமோ).'],
  swap: ['Demo: you could use the swaps listed for it; see the swaps panel. Ask again with a real backend for a full answer.', 'डेमो: सूचीबद्ध विकल्प इस्तेमाल करें; विकल्प पैनल देखें।', 'டெமோ: பட்டியலிட்ட மாற்றுகளைப் பயன்படுத்தலாம்; மாற்று பகுதியைப் பாருங்கள்.'],
  shown: ['Opened it on screen (demo).', 'स्क्रीन पर खोल दिया (डेमो)।', 'திரையில் திறந்தேன் (டெமோ).'],
  next: ['Next step is up.', 'अगला चरण सामने है।', 'அடுத்த படி வந்துவிட்டது.'],
}
const pick = (key: keyof typeof SAY, req: SousRequest) => SAY[key][{ en: 0, hi: 1, ta: 2 }[req.lang]]

export function demoAssist(req: SousRequest, steps: PaceStep[]): SousReply {
  const last = req.messages.at(-1)!
  const n = req.messages.length
  let text: string | null = null, wanted: [string, Args][] = []
  if (last.content.some((b) => 'toolResult' in b)) { // tools ran: continue the egg loop, or confirm once, briefly
    const at = req.messages.findLastIndex((m) => m.role === 'user' && m.content.some((b) => 'text' in b))
    const asked = req.messages[at]
    const words = asked?.content.map((b) => ('text' in b ? b.text : '')).join('\n').split('\n').at(-1)!.toLowerCase() ?? ''
    const called = new Set(req.messages.slice(at).flatMap((m) => m.content.flatMap((b) => ('toolUse' in b ? [b.toolUse.name] : []))))
    if (/timer/.test(words) && /egg|anda|முட்டை/.test(words) && !called.has('timer_start')) wanted = [['timer_start', { name: 'eggs', minutes: 10 }]]
    else if (/timer/.test(words) && /egg|anda|முட்டை/.test(words)) text = pick('eggs', req)
    else if (/have|out of|instead/.test(words)) text = pick('swap', req)
    else if (/how (do|to)|show me|look right|check/.test(words)) text = pick('shown', req)
    else text = /done with|finished|move on|skip/.test(words) ? pick('next', req) : null
  } else {
    const said = last.content.map((b) => ('text' in b ? b.text : '')).join(' ').split('\n').at(-1)!.toLowerCase()
    const at = said.match(/\b(?:at|by)\s+(\d{1,2})(?::(\d\d))?\s*(am|pm)?/)
    if (at) {
      const h = Number(at[1]) % 12 + (at[3] === 'am' ? 0 : 12), d = new Date(Date.parse(req.state.now))
      d.setHours(h, Number(at[2] ?? 0), 0, 0)
      if (d.getTime() <= Date.parse(req.state.now)) d.setDate(d.getDate() + 1)
      text = pick('deadline', req).replace('{at}', d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }))
      wanted = [['set_deadline', { at: d.toISOString() }], ['replan', { reason: 'Timeline reworked for your deadline.' }]]
    } else if (/timer/.test(said) && /egg|anda|முட்டை/.test(said) && !/\d/.test(said)) wanted = [['web_search', { query: 'how long to boil eggs' }]]
    else if (/don'?t have|out of|ran out|instead of/.test(said)) wanted = [['find_swaps', { ingredient: said.replace(/.*(?:have|of)\s+/, '').trim() || 'ingredient' }]]
    else if (/how (do i|to) use|show me how|what does .* look like/.test(said)) wanted = [['show_reference', { query: said.replace(/.*(?:use|how to|show me how to|show me)\s+/, '').trim() || said, kind: 'video' }]]
    else if (/look right|check my dish|does this look/.test(said)) wanted = [['check_dish', {}]]
    else if (/burn|smok|jal|जल|கருகு|தீய/.test(said)) text = pick('burn', req)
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
