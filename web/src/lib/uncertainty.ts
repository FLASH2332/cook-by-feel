// Where the data is weak, say so in plain words in the cook's language. Pure: notices, flags and confidence in,
// {level, text, action} out. Shown by components/Uncertain.tsx.
import type { Ingredient, Lang, Step } from '../types'

export const ASK_BELOW = 0.6 // mirrors backend/andaaz/confidence.py

export interface Uncertainty {
  code: string
  level: 'info' | 'warn'
  text_en: string; text_hi: string; text_ta: string
  action?: 'ask_paati'
}
const U = (code: string, level: Uncertainty['level'], en: string, hi: string, ta: string, action?: 'ask_paati'): Uncertainty =>
  ({ code, level, text_en: en, text_hi: hi, text_ta: ta, action })

export const uncertaintyText = (u: Uncertainty, lang: Lang) => (lang === 'hi' ? u.text_hi : lang === 'ta' ? u.text_ta : u.text_en)

const NOTICES: Record<string, Uncertainty> = {
  no_speech: U('no_speech', 'warn',
    "I couldn't hear anyone in this video, so amounts come from what the camera saw. Please check them.",
    'इस वीडियो में किसी की आवाज़ सुनाई नहीं दी, इसलिए मात्राएँ कैमरे में जो दिखा उससे हैं। कृपया जाँच लें।',
    'இந்த வீடியோவில் யாருடைய குரலும் கேட்கவில்லை, அதனால் அளவுகள் கேமராவில் தெரிந்ததிலிருந்து. தயவுசெய்து சரிபாருங்கள்.', 'ask_paati'),
}
export const noticeUncertainty = (code: string): Uncertainty | null => NOTICES[code] ?? null

const STEP_FLAGS: Record<string, Uncertainty> = {
  quote_unverified: U('quote_unverified', 'info',
    "I couldn't match this to what was said.", 'मैं इसे उनके शब्दों से मिला नहीं पाया।', 'இதை அவர் வார்த்தைகளுடன் என்னால் பொருத்த முடியவில்லை.'),
  bad_timestamp: U('bad_timestamp', 'info',
    'The video time for this step may be off, so the clip might start in the wrong place.',
    'इस चरण का वीडियो समय गलत हो सकता है, क्लिप ग़लत जगह से शुरू हो सकती है।',
    'இந்தப் படியின் வீடியோ நேரம் தவறாக இருக்கலாம், கிளிப் தவறான இடத்தில் தொடங்கலாம்.'),
  resplit: U('resplit', 'info',
    'This step was split again to fit the video, so it may not match the exact words.',
    'यह चरण वीडियो के हिसाब से दोबारा बाँटा गया है, उनके शब्दों से पूरी तरह न मिले।',
    'இந்தப் படி வீடியோவுக்கேற்ப மீண்டும் பிரிக்கப்பட்டது, அவர் சொற்களுடன் முழுமையாக ஒத்துப்போகாமல் இருக்கலாம்.'),
  invalid: U('invalid', 'warn',
    'Something about this step looked wrong when I checked it. Please watch the clip.',
    'जाँच में इस चरण में कुछ गड़बड़ दिखी। कृपया क्लिप देखें।',
    'சரிபார்த்தபோது இந்தப் படியில் ஏதோ தவறு தெரிந்தது. கிளிப்பைப் பாருங்கள்.'),
  unknown_ingredient: U('unknown_ingredient', 'info',
    'This step mentions something not in the ingredient list.',
    'इस चरण में ऐसी चीज़ है जो सामग्री सूची में नहीं है।',
    'இந்தப் படியில் பொருட்கள் பட்டியலில் இல்லாத ஒன்று உள்ளது.'),
}
export const stepUncertainties = (s: Pick<Step, 'flags'>): Uncertainty[] =>
  s.flags.flatMap((f) => (STEP_FLAGS[f] ? [STEP_FLAGS[f]] : []))

/** Weak spots in an ingredient's amount. Nothing for amounts the cook confirmed. */
export function amountUncertainties(i: Ingredient): Uncertainty[] {
  const a = i.amount
  if (a.confirmed || a.source === 'paati') return []
  if (a.to_taste) return [U('to_taste', 'info',
    'This is added to taste, so this range is only a fallback.',
    'यह स्वाद के अनुसार डाला जाता है, यह सीमा सिर्फ़ अंदाज़ा है।',
    'இது சுவைக்கேற்ப போடப்படுகிறது, இந்த அளவு ஒரு தோராயம் மட்டுமே.', 'ask_paati')]
  if (a.min === null) {
    return a.phrase_key === 'katori'
      ? [U('family_missing', 'warn',
        "I don't know how big your katori is yet, so there is no amount. Add it under “What I've learned”.",
        'आपकी कटोरी कितनी बड़ी है यह मुझे अभी पता नहीं, इसलिए मात्रा नहीं है। “What I’ve learned” में जोड़ें।',
        'உங்கள் கிண்ணம் எவ்வளவு பெரியது என்று தெரியவில்லை, அதனால் அளவு இல்லை. “What I’ve learned” இல் சேர்க்கவும்.', 'ask_paati')]
      : [U('unresolved', 'warn',
        "I couldn't work out an amount for this. Please ask the cook.",
        'इसकी मात्रा मैं तय नहीं कर पाया। कृपया पकाने वाले से पूछें।',
        'இதன் அளவை என்னால் கண்டுபிடிக்க முடியவில்லை. சமைத்தவரிடம் கேளுங்கள்.', 'ask_paati')]
  }
  if (a.confidence < ASK_BELOW) {
    const p = a.phrase
    return [U('low_confidence', 'warn',
      `I'm not sure about this amount${p ? `: estimated from “${p}”` : ''}.`,
      `इस मात्रा का मुझे पक्का नहीं पता${p ? `: “${p}” से अंदाज़ा` : ''}।`,
      `இந்த அளவு எனக்கு உறுதியாகத் தெரியவில்லை${p ? `: “${p}” இலிருந்து மதிப்பீடு` : ''}.`, 'ask_paati')]
  }
  return []
}

/** For the Cook screen's small "uncertain" tag. */
export const stepIsUncertain = (s: Step, byId: Map<string, Ingredient>) =>
  stepUncertainties(s).length > 0 || s.ingredient_ids.some((x) => { const i = byId.get(x); return !!i && amountUncertainties(i).length > 0 })

export const UNCERTAIN_TAG: Record<Lang, string> = { en: 'not sure', hi: 'पक्का नहीं', ta: 'உறுதியில்லை' }
export const ASK_PAATI: Record<Lang, string> = { en: 'Ask the cook', hi: 'पकाने वाले से पूछें', ta: 'சமைத்தவரிடம் கேளுங்கள்' }
