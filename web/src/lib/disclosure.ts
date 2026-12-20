// What was written by a model or by code, rather than said by the cook. One table, three languages.
import type { Lang } from '../types'

export type DisclosureKind =
  | 'translation' | 'suggestion' | 'hint' | 'reference' | 'frame' | 'chat' | 'sous' | 'rescue' | 'estimate' | 'dish'
export type Maker = 'model' | 'code' | 'video' | 'other'

export const DISCLOSURE: Record<DisclosureKind, { maker: Maker; text: [string, string, string]; long: [string, string, string] }> = {
  translation: { maker: 'model',
    text: ['AI-written translation', 'AI द्वारा लिखा अनुवाद', 'AI எழுதிய மொழிபெயர்ப்பு'],
    long: ['Hindi and Tamil step text is written by a model from the English steps, not said in the video.',
      'हिन्दी और तमिल चरण मॉडल ने अंग्रेज़ी चरणों से लिखे हैं, वीडियो में नहीं कहे गए।',
      'இந்தி, தமிழ் படிகளை மாடல் ஆங்கிலப் படிகளிலிருந்து எழுதியது, வீடியோவில் சொன்னது அல்ல.'] },
  suggestion: { maker: 'model',
    text: ['Suggestion, not from the video', 'सुझाव, वीडियो से नहीं', 'பரிந்துரை, வீடியோவிலிருந்து அல்ல'],
    long: ['Swaps and variants are ideas from a model about how families change a dish. They are not from the video.',
      'विकल्प और बदलाव मॉडल के सुझाव हैं। वीडियो से नहीं।',
      'மாற்றுகளும் வேறுபாடுகளும் மாடலின் யோசனைகள். வீடியோவிலிருந்து அல்ல.'] },
  hint: { maker: 'model',
    text: ['AI hint, not medical advice', 'AI संकेत, चिकित्सा सलाह नहीं', 'AI குறிப்பு, மருத்துவ ஆலோசனை அல்ல'],
    long: ['Why-it-is-there notes and health hints are general information, not from the video.',
      'सामग्री की भूमिका और स्वास्थ्य संकेत सामान्य जानकारी हैं, वीडियो से नहीं।',
      'பொருளின் பங்கும் ஆரோக்கியக் குறிப்புகளும் பொதுத் தகவல், வீடியோவிலிருந்து அல்ல.'] },
  reference: { maker: 'other',
    text: ['Picture from Wikimedia, not the video', 'Wikimedia का चित्र, वीडियो का नहीं', 'விக்கிமீடியா படம், வீடியோவிலிருந்து அல்ல'],
    long: ['Reference pictures come from Wikimedia Commons with their author and licence. They show what a thing is.',
      'संदर्भ चित्र Wikimedia Commons से हैं, लेखक और लाइसेंस के साथ।',
      'குறிப்புப் படங்கள் விக்கிமீடியா காமன்ஸிலிருந்து, ஆசிரியர் உரிமத்துடன்.'] },
  dish: { maker: 'model',
    text: ['AI look at your photo', 'आपकी फ़ोटो पर AI की नज़र', 'உங்கள் படத்தை AI பார்த்தது'],
    long: ["A model compared your photo with the step and the video's frame. It judges looks only, not taste or safety.",
      'मॉडल ने आपकी फ़ोटो को चरण और वीडियो की फ़्रेम से मिलाया। यह सिर्फ़ दिखावट देखता है, स्वाद या सुरक्षा नहीं।',
      'மாடல் உங்கள் படத்தை படியுடனும் வீடியோவின் படத்துடனும் ஒப்பிட்டது. தோற்றத்தை மட்டுமே பார்க்கும், சுவை அல்லது பாதுகாப்பை அல்ல.'] },
  frame: { maker: 'video',
    text: ['Frame from the video', 'वीडियो की फ़्रेम', 'வீடியோவிலிருந்து எடுத்த படம்'],
    long: ['Step pictures are real frames cut from the video. Nothing is generated.',
      'चरणों के चित्र वीडियो की असली फ़्रेम हैं। कुछ बनाया नहीं गया।',
      'படிகளின் படங்கள் வீடியோவிலிருந்து எடுத்த உண்மையான படங்கள்.'] },
  chat: { maker: 'model',
    text: ['AI answer from the video', 'वीडियो पर आधारित AI जवाब', 'வீடியோவை ஒட்டிய AI பதில்'],
    long: ['Answers to your questions are written by a model using the recipe and the transcript. Check the cited clip.',
      'आपके सवालों के जवाब मॉडल लिखता है। बताई गई क्लिप देखें।',
      'உங்கள் கேள்விகளுக்கான பதில்களை மாடல் எழுதுகிறது. குறிப்பிட்ட கிளிப்பைப் பாருங்கள்.'] },
  sous: { maker: 'model',
    text: ['AI sous-chef', 'AI सहायक', 'AI உதவியாளர்'],
    long: ['The sous-chef is a model. It can be wrong; the recipe’s steps win.',
      'सहायक एक मॉडल है। गलत हो सकता है; रेसिपी के चरण ही सही हैं।',
      'உதவியாளர் ஒரு மாடல். தவறாகலாம்; செய்முறையின் படிகளே சரி.'] },
  rescue: { maker: 'model',
    text: ['AI suggestion', 'AI सुझाव', 'AI பரிந்துரை'],
    long: ['Rescue tips for a cooking mistake are suggestions from a model, not from the video.',
      'गलती सुधारने के उपाय मॉडल के सुझाव हैं, वीडियो से नहीं।',
      'தவறைச் சரிசெய்யும் குறிப்புகள் மாடலின் பரிந்துரை, வீடியோவிலிருந்து அல்ல.'] },
  estimate: { maker: 'code',
    text: ['Estimated by code from the phrase', 'उनके शब्द से कोड का अनुमान', 'அவர் சொன்னதிலிருந்து கணினி மதிப்பீடு'],
    long: ['By-eye amounts like “konjam” become ranges using a fixed table in code. Ask the cook to confirm.',
      '“थोड़ा” जैसे अंदाज़ को कोड की तालिका से मात्रा में बदला जाता है। पकाने वाले से पुष्टि करवाएँ।',
      '“கொஞ்சம்” போன்றவை குறியீட்டு அட்டவணையால் அளவாக மாற்றப்படுகின்றன. சமைத்தவரிடம் உறுதிசெய்யுங்கள்.'] },
}

const IDX: Record<Lang, 0 | 1 | 2> = { en: 0, hi: 1, ta: 2 }
export const disclosureText = (k: DisclosureKind, lang: Lang) => DISCLOSURE[k].text[IDX[lang]]
export const disclosureLong = (k: DisclosureKind, lang: Lang) => DISCLOSURE[k].long[IDX[lang]]

/** A step's text in this language was written by the model (not the English that came from the cook's words). */
export const isTranslated = (s: { text_hi: string; text_ta: string }, lang: Lang) =>
  (lang === 'hi' && !!s.text_hi) || (lang === 'ta' && !!s.text_ta)
