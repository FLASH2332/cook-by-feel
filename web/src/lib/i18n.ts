// UI labels in English, Hindi and Tamil. The chosen language is remembered on this phone.
import { useState } from 'react'
import type { Lang } from '../types'

const L = {
  step: ['Step', 'चरण', 'படி'],
  of: ['of', '/', '/'],
  next: ['Next', 'आगे', 'அடுத்து'],
  back: ['Back', 'पीछे', 'முன்னாடி'],
  done: ['Done', 'हो गया', 'முடிந்தது'],
  readAloud: ['Read aloud', 'सुनाओ', 'படித்துக் காட்டு'],
  noTamilVoice: ['AWS has no Tamil voice, so this step is text only.', 'AWS में तमिल आवाज़ नहीं है, सिर्फ़ लिखा हुआ।', 'AWS-ல் தமிழ் குரல் இல்லை, எழுத்து மட்டும்.'],
  youNeed: ['You need', 'चाहिए', 'தேவை'],
  startTimer: ['Start timer', 'टाइमर शुरू', 'டைமர் தொடங்கு'],
  pause: ['Pause', 'रोको', 'நிறுத்து'],
  resume: ['Resume', 'चालू', 'தொடர்'],
  reset: ['Reset', 'फिर से', 'மீண்டும்'],
  timeUp: ['Time up', 'समय पूरा', 'நேரம் முடிந்தது'],
  whistles: ['Whistles', 'सीटी', 'விசில்'],
  listen: ['Listen for whistles', 'सीटी सुनो', 'விசில் கேள்'],
  experimental: ['Experimental: count by hand too', 'प्रयोग: हाथ से भी गिनें', 'சோதனை: கையாலும் எண்ணுங்கள்'],
  isItLikeThis: ['Is it like this now?', 'क्या अब ऐसा है?', 'இப்போது இப்படி இருக்கிறதா?'],
  yes: ['Yes', 'हाँ', 'ஆமாம்'],
  notYet: ['Not yet', 'अभी नहीं', 'இன்னும் இல்லை'],
  waitMore: ['Give it a little longer and check again in a minute.', 'थोड़ा और रुकें, एक मिनट में फिर देखें।', 'இன்னும் கொஞ்சம் நேரம் விடுங்கள், ஒரு நிமிடத்தில் மீண்டும் பாருங்கள்.'],
  askQuestion: ['Ask a question about this step', 'इस चरण के बारे में पूछें', 'இந்த படியைப் பற்றி கேளுங்கள்'],
  ask: ['Ask', 'पूछो', 'கேள்'],
  voiceOn: ['Listening for "next", "back", "repeat"', '"अगला", "पीछे", "फिर से" सुन रहे हैं', '"அடுத்து", "முன்னாடி", "மறுபடியும்" கேட்கிறது'],
  voiceOff: ['Voice commands', 'आवाज़ से चलाएं', 'குரல் கட்டளை'],
  allergyQ: ['Is anyone eating allergic to', 'क्या खाने वालों में किसी को इससे एलर्जी है:', 'சாப்பிடுபவர்களில் யாருக்காவது ஒவ்வாமை உள்ளதா:'],
  no: ['No', 'नहीं', 'இல்லை'],
  allergyNote: ['Watch the marked ingredients. Ask about a swap on that step.', 'निशान वाली चीज़ों पर ध्यान दें। उस चरण पर विकल्प पूछें।', 'குறித்த பொருட்களை கவனியுங்கள். அந்த படியில் மாற்று கேளுங்கள்.'],
  startCooking: ['Start cooking', 'पकाना शुरू करें', 'சமைக்கத் தொடங்கு'],
  servedWarm: ['All steps done. Serve it warm.', 'सब हो गया। गरम परोसें।', 'எல்லாம் முடிந்தது. சூடாக பரிமாறுங்கள்.'],
  toTaste: ['to taste', 'स्वाद अनुसार', 'சுவைக்கேற்ப'],
  allergen: ['allergen', 'एलर्जी', 'ஒவ்வாமை'],
  gather: ['Gather your ingredients', 'सामग्री जुटा लें', 'பொருட்களை எடுத்து வையுங்கள்'],
  ingredients: ['Ingredients', 'सामग्री', 'பொருட்கள்'],
  continueFrom: ['Continue from', 'यहाँ से जारी रखें:', 'இங்கிருந்து தொடர்:'],
  timersRunning: ['timers', 'टाइमर', 'டைமர்கள்'],
  startOver: ['Start over', 'शुरू से', 'முதலிலிருந்து'],
  readSteps: ['Read steps aloud', 'चरण पढ़कर सुनाओ', 'படிகளை வாசி'],
  feedback: ['How did it turn out?', 'कैसा बना?', 'எப்படி வந்தது?'],
  feedbackBtn: ['Feedback', 'राय दें', 'கருத்து'],
  watchPaati: ['Watch Paati do this', 'पाटी को करते देखें', 'பாட்டி செய்வதைப் பாருங்கள்'],
  newTimer: ['New timer', 'नया टाइमर', 'புதிய டைமர்'],
  timerName: ['Name (e.g. dal)', 'नाम (जैसे दाल)', 'பெயர் (எ.கா. பருப்பு)'],
  minutes: ['minutes', 'मिनट', 'நிமிடம்'],
  goToStep: ['Go to that step', 'उस चरण पर जाएँ', 'அந்த படிக்குச் செல்'],
  close: ['Close', 'बंद करें', 'மூடு'],
  more: ['More', 'और', 'மேலும்'],
  leaveCook: ['Leave cooking', 'पकाना छोड़ें', 'சமையலை விடு'],
  swap: ['swap', 'विकल्प', 'மாற்று'],
  notes: ['Notes for the family', 'परिवार के लिए नोट', 'குடும்பத்துக்கான குறிப்புகள்'],
  plan: ['Plan', 'योजना', 'திட்டம்'],
  serveAt: ['Serve at', 'परोसने का समय', 'பரிமாறும் நேரம்'],
  behind: ['behind', 'पीछे', 'தாமதம்'],
  onTrack: ['On time', 'समय पर', 'நேரத்தில்'],
  rescueTitle: ['Rescue the dish', 'खाना बचाइए', 'சமையலைக் காப்பாற்றுங்கள்'],
  fixBtn: ['Fix a problem', 'समस्या ठीक करें', 'சிக்கலைச் சரிசெய்'],
  fixAsk: ['What went wrong?', 'क्या गड़बड़ हुई?', 'என்ன தவறு நடந்தது?'],
  rescueSkipped: ['Left out for your allergy', 'एलर्जी के कारण छोड़ा', 'ஒவ்வாமையால் தவிர்க்கப்பட்டது'],
  autoTimer: ['Tap Next: the timer starts by itself', 'आगे दबाते ही टाइमर अपने आप चालू होगा', 'அடுத்து அழுத்தினால் டைமர் தானாகத் தொடங்கும்'],
} satisfies Record<string, [string, string, string]>

export type Label = keyof typeof L
const IDX: Record<Lang, number> = { en: 0, hi: 1, ta: 2 }

export const t = (lang: Lang, key: Label) => L[key][IDX[lang]]

export const LANG_NAMES: Record<Lang, string> = { en: 'English', hi: 'हिन्दी', ta: 'தமிழ்' }

export function useLang(): [Lang, (l: Lang) => void] {
  const [lang, setLang] = useState<Lang>(() => (localStorage.getItem('andaaz-lang') as Lang) ?? 'en')
  return [lang, (l) => { localStorage.setItem('andaaz-lang', l); setLang(l) }]
}

/** The step/question text in a language, falling back to English when a translation is missing. */
export const textIn = (o: { text_en: string; text_hi: string; text_ta: string }, lang: Lang) =>
  (lang === 'hi' ? o.text_hi : lang === 'ta' ? o.text_ta : o.text_en) || o.text_en
