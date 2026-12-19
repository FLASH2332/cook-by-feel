// The fast path: obvious spoken commands become CookActions on the phone, instantly and without the model.
// English, Hindi and Tamil (native script and how Indian recognisers romanise them). Anything not matched here
// goes to the model, but only if it was addressed to the sous-chef (see addressed()).
import type { CookAction, Panel } from '../cookActions'
import { matchCommand } from '../commands'
import type { Lang } from '../../types'

const NUMBER_WORDS: Record<string, number> = {
  one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10, fifteen: 15, twenty: 20,
  thirty: 30, forty: 40, half: 0.5, a: 1, an: 1,
  ek: 1, do: 2, teen: 3, char: 4, chaar: 4, panch: 5, paanch: 5, chhe: 6, saat: 7, aath: 8, nau: 9, das: 10,
  pandrah: 15, bees: 20, tees: 30, 'एक': 1, 'दो': 2, 'तीन': 3, 'चार': 4, 'पांच': 5, 'पाँच': 5, 'दस': 10, 'बीस': 20,
  onnu: 1, rendu: 2, moonu: 3, naalu: 4, anju: 5, aaru: 6, ezhu: 7, ettu: 8, pathu: 10, irupathu: 20,
  'ஒன்று': 1, 'இரண்டு': 2, 'மூன்று': 3, 'நான்கு': 4, 'ஐந்து': 5, 'பத்து': 10,
}
const NUM = `(\\d+(?:\\.\\d+)?|${Object.keys(NUMBER_WORDS).join('|')})`
const MIN = '(?:minutes|minute|mins|min|मिनट|minat|nimisham|nimidam|நிமிடம்|நிமிஷம்)'
const TIMER = '(?:timer|टाइमर|டைமர்)'
const num = (w: string) => NUMBER_WORDS[w] ?? Number(w)

// Devanagari and Tamil digits to ASCII, punctuation out, one space between words.
export const norm = (s: string) => ` ${s.toLowerCase()
  .replace(/[०-९]/g, (d) => String(d.charCodeAt(0) - 0x966)).replace(/[௦-௯]/g, (d) => String(d.charCodeAt(0) - 0xbe6))
  .replace(/[.,!?।]/g, ' ').replace(/\s+/g, ' ').trim()} `

const has = (text: string, re: string) => new RegExp(re, 'u').test(text)
const POLITE = new Set(['please', 'now', 'ok', 'okay', 'again', 'karo', 'kar', 'do', 'dijiye', 'kijiye', 'pannunga', 'pannu', 'seyyungal', 'thanks', 'करो', 'कर', 'दो', 'दीजिए', 'कीजिए', 'செய்', 'செய்யுங்கள்', 'பண்ணு', 'பண்ணுங்கள்'])
const FILLER = new Set(['the', 'my', 'a', 'that', 'this', 'please', 'timer', 'टाइमर', 'டைமர்', 'for', 'ka', 'ki', 'ke'])
const cleanName = (s: string | undefined) => s?.split(' ').filter((w) => w && !FILLER.has(w)).join(' ') || undefined

const PANELS: [Panel, string][] = [
  ['ingredients', '(ingredients?|saman|samaan|सामान|सामग्री|samagri|porutkal|பொருட்கள்|பொருள்)'],
  ['swaps', '(swaps?|substitutes?|alternatives?|replacements?|badle|विकल्प|maatru|மாற்று)'],
  ['video', '(video|clip|वीडियो|வீடியோ)'],
  ['timers', '(timers|टाइमर्स)'],
  ['plan', '(plan|timeline|schedule|योजना)'],
]
const SHOW = '(show|open|see|display|dikhao|dikha|दिखाओ|दिखा|kaattu|kattu|காட்டு|காண்பி)'
const LANG_WORDS: [Lang, string][] = [['en', '(english|अंग्रेज़ी|அங்கிலம்|ஆங்கிலம்)'], ['hi', '(hindi|हिंदी|हिन्दी|ஹிந்தி)'], ['ta', '(tamil|तमिल|தமிழ்)']]
const QUESTION = /\?|^\s*(what|how|when|why|where|which|who|should|can|could|is|are|does|will|shall|kya|kaise|kitna|kitni|kab|kyun|kaun|enna|eppadi|evvalavu|eppo|yen|ethu)\b|क्या|कैसे|कितना|कब|क्यों|என்ன|எப்படி|எவ்வளவு|எப்போ/

/** Actions for an obvious command, or null (then it may go to the model). */
export function matchFast(said: string): CookAction[] | null {
  if (QUESTION.test(said.toLowerCase())) return null
  const text = norm(said), words = text.trim().split(' ').length
  if (words > 10) return null
  let m: RegExpMatchArray | null

  for (const [lang, re] of LANG_WORDS)
    if (has(text, `(switch|change|speak|talk|bolo|baat|pesu|பேசு).*${re}|${re} (mein|me|में|la|ல|il|ில்)`))
      return [{ type: 'set_language', lang }]

  // add N minutes (to the dal timer) / N minute aur
  if ((m = text.match(new RegExp(`(?:add|extend|plus|aur|और|innum|இன்னும்) ${NUM} (?:more )?${MIN}(?: (?:more|extra))?(?: (?:to|for|on) (?:the )?(.+?))?(?: ${TIMER})? $`, 'u'))
    ?? text.match(new RegExp(` ${NUM} ${MIN} (?:aur|और|more|innum|இன்னும்)(?: (?:to|for) (?:the )?(.+?))?(?: ${TIMER})? $`, 'u'))))
    return [{ type: 'timer', op: 'add_time', minutes: num(m[1]), name: cleanName(m[2]) }]

  // a 5 minute timer (for rice) / timer for 5 minutes / chawal ke liye 5 minute ka timer
  if (has(text, TIMER) && (m = text.match(new RegExp(` ${NUM} ${MIN}`, 'u')))) {
    const name = text.match(/ for (?:the )?([^\d]+?)(?: timer)? $/u)?.[1] ?? text.match(/ (\S+(?: \S+)?) (?:ke liye|के लिए|ku|க்கு) /u)?.[1]
      ?? text.match(new RegExp(`(?:start|set|put|laga|lagao|लगाओ|vai|வை)?\\s*(?:a |the )?(\\S+) ${TIMER} (?:for )?${NUM}`, 'u'))?.[1]
    return [{ type: 'timer', op: 'start', minutes: num(m[1]), name: cleanName(name?.replace(new RegExp(`\\b${NUM}\\b|${MIN}`, 'gu'), '')) }]
  }

  // pause / resume / reset / cancel (the dal) timer, either word order
  const OPS: [Extract<CookAction, { type: 'timer' }>['op'], string][] = [
    ['pause', '(pause|hold|stop|roko|रोको|ruko|niruthu|நிறுத்து)'],
    ['resume', '(resume|continue|unpause|chalu|चालू|chalao|thodar|தொடர்)'],
    ['reset', '(reset|restart|फिर से शुरू)'],
    ['cancel', '(cancel|delete|remove|clear|band|बंद|hatao|हटाओ|vendam|வேண்டாம்)'],
    ['start', '(start|begin|set|laga|lagao|लगाओ|shuru|शुरू|vai|வை|aarambi)'],
  ]
  // Complete only when nothing but politeness follows: "start a timer I want to boil eggs" has no time, so the model decides.
  if (has(text, TIMER)) for (const [op, re] of OPS) {
    if ((m = text.match(new RegExp(`${re} (?:the |my )?(?<name>.*?)\\s?${TIMER}`, 'u')) ?? text.match(new RegExp(`(?<name>.*?)\\s?${TIMER} (?:ko )?${re}`, 'u')))) {
      const rest = text.slice(m.index! + m[0].length).trim().split(' ').filter(Boolean)
      return rest.every((w) => POLITE.has(w)) ? [{ type: 'timer', op, name: cleanName(m.groups!.name.trim()) }] : null
    }
  }

  if (has(text, '(play|start|chalao|चलाओ|podu|போடு|dikhao).*(video|clip|वीडियो|வீடியோ)|(video|वीडियो|வீடியோ) (play|chalao|चलाओ|podu|போடு)'))
    return [{ type: 'video', op: 'play' }]
  if (has(text, '(pause|stop|roko|रोको|niruthu).*(video|clip|वीडियो|வீடியோ)|(video|वीडियो|வீடியோ) (pause|stop|roko|रोको)'))
    return [{ type: 'video', op: 'pause' }]
  if (has(text, '(replay|again|phir se|dobara|marubadiyum).*(video|clip|वीडियो|வீடியோ)|(video|clip) (again|phir se|dobara)|^ show me how( (it|this|that|she does it|paati does it|to do (it|this|that)))? $|^ (kaise karte|kaise karti) $'))
    return [{ type: 'video', op: 'replay' }]

  if ((m = text.match(/ (?:go to |goto |jump to )?(?:step|चरण|padi|படி) (\d+) /u))) return [{ type: 'goto_step', to: Number(m[1]) }]
  if (has(text, ' (first step|start over|from the (start|beginning)|shuru se|शुरू से) ')) return [{ type: 'goto_step', to: 'first' }]
  if (has(text, '(back to|go to) (the )?ingredients')) return [{ type: 'goto_step', to: 'ingredients' }]

  if (has(text, `(hide|close|band karo) (the )?(panel|sidebar|${PANELS.map((p) => p[1]).join('|')})`)) return [{ type: 'show', panel: 'none' }]
  if (has(text, ' (feedback|how did it turn out|kaisa bana|कैसा बना) ')) return [{ type: 'feedback', open: true }]
  for (const [panel, re] of PANELS)
    if (has(text, `${SHOW}.*${re}|${re}.*${SHOW}`) || (words <= 2 && has(text, ` ${re} `))) return [{ type: 'show', panel }]

  if (has(text, ' (read (it|the step|this|aloud|again)|padho|पढ़ो|sunao|सुनाओ|padi|படி) ')) return [{ type: 'read_step' }]
  if (has(text, ' (replan|re-plan|plan again|redo the plan|new plan) ')) return [{ type: 'replan', reason: 'cook asked' }]
  if (has(text, ' (be quiet|stop talking|shut up|chup|चुप|pesadhe|பேசாதே) ')) return [{ type: 'stop_speaking' }]

  // The old one-word commands, only for short phrases: "I'll stop and check the next step" is not "next".
  if (words > 4) return null
  const c = matchCommand(said)
  return c === 'next' ? [{ type: 'goto_step', to: 'next' }] : c === 'back' ? [{ type: 'goto_step', to: 'back' }]
    : c === 'repeat' ? [{ type: 'read_step' }] : c === 'start_timer' ? [{ type: 'timer', op: 'start' }]
    : c === 'stop' ? [{ type: 'stop_speaking' }] : null
}

const YES = / (yes|yeah|yep|ok|okay|sure|do it|go ahead|anyway|confirm|haan|ha|han|हाँ|हां|ठीक|theek|kar do|aamam|aama|sari|சரி|ஆமாம்|ஆமா|seyyungal) /u
const NO = / (no|nope|don't|cancel|leave it|keep it|nahin|nahi|नहीं|mat|vendam|venda|illa|இல்லை|வேண்டாம்) /u
/** A reply to "say yes to do it anyway": true, false, or null when it is neither. */
export function yesNo(said: string): boolean | null {
  const text = norm(said)
  return NO.test(text) ? false : YES.test(text) ? true : null
}

const WAKE = /\b(chef|sous|paati|patti|paatti|andaaz|helper|assistant|dost)\b|पाटी|பாட்டி/u
const KITCHEN = /\b(timer|minutes?|step|burn\w*|smok\w*|stuck|help|wait|late|guests?|serve|serving|ready|done|leave|hurry|slow|deadline|salt|ghee|heat|flame|stove|recipe|ingredients?|jal|jala|namak|aanch|mehman|uppu|nei|adupu|mudinjiduchu)\b|जल|नमक|आँच|मेहमान|உப்பு|நெய்|அடுப்பு|தீ/u
/** Worth sending to the model: addressed to the sous-chef, a question, or about the cooking. Kitchen chatter isn't. */
// A missing ingredient or a doubt is for the sous-chef too ("I don't have jaggery", "can I use honey instead").
const DOUBT = new RegExp([
  "\\b(don'?t have|do not have|haven'?t (got|any)|have no|i'?m out of|ran out of|run out of|running out of|out of \\w+|no more|(am|i'?m) missing)\\b",
  "\\b(instead of|in place of|substitute|replace\\w*|swap\\w*|alternative|is it (ok|okay|fine|alright)|will it (work|do)|can i (use|skip|add|replace|leave|make|put)|show me|tell me|explain|how (to|do|can)|what (if|can|do)|why)\\b",
  "nahi hai|nahin hai|nahi hain|khatam|ke bajay|ki jagah|chalega|chalegi|नहीं है|नहीं हैं|खत्म|खतम|की जगह|चलेगा|चलेगी",
  "\\billa(i|ye)?\\b|theernthu|theerndhu|mudinjiduchu|pathila|badhila|iruntha|இல்லை|இல்ல|தீர்ந்து|முடிந்து|பதிலாக|ஆகுமா|சரியா",
].join('|'), 'u')
export const addressed = (said: string) => { const t = said.toLowerCase(); return WAKE.test(t) || QUESTION.test(t) || KITCHEN.test(t) || DOUBT.test(t) }

/** The cook asked for a timer to be started (any wording): the agent checks that one really was. */
export const wantsTimer = (said: string) => has(norm(said), TIMER) && has(norm(said), '(start|set|put|begin|laga|lagao|लगाओ|लगा|shuru|शुरू|vai|வை)') && !QUESTION.test(said.toLowerCase())
