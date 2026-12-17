// Hands-free commands from SpeechRecognition text, in English, Hindi and Tamil (native script and
// how Indian English recognisers romanise them). Pure so it can be tested.

export type Command = 'next' | 'back' | 'repeat' | 'start_timer' | 'stop'

// Checked in this order, so "start timer" wins over "stop" and "phir se" isn't read as anything else.
const PATTERNS: [Command, string[]][] = [
  ['start_timer', ['start timer', 'start the timer', 'timer start', 'timer on', 'timer chalu', 'timer laga',
    'टाइमर शुरू', 'टाइमर चालू', 'டைமர் ஆன்', 'டைமர் வை', 'timer vai']],
  ['repeat', ['repeat', 'again', 'say again', 'phir se', 'fir se', 'dobara', 'फिर से', 'दोबारा',
    'marubadiyum', 'thirumba', 'மறுபடியும்', 'திரும்ப']],
  ['next', ['next', 'agla', 'agle', 'aage', 'अगला', 'अगले', 'आगे', 'adutha', 'aduthu', 'adutthu',
    'அடுத்த', 'அடுத்து']],
  ['back', ['back', 'previous', 'go back', 'peeche', 'piche', 'pichla', 'पीछे', 'पिछला', 'munnadi',
    'munnaadi', 'முன்னாடி', 'முந்தைய']],
  ['stop', ['stop', 'quiet', 'ruko', 'bas', 'रुको', 'बस', 'niruthu', 'nirutthu', 'pothum', 'நிறுத்து', 'போதும்']],
]

const norm = (s: string) => ` ${s.toLowerCase().replace(/[.,!?।]/g, ' ').replace(/\s+/g, ' ').trim()} `

/** The command in a recognised phrase, or null. Whole words only: "backpack" is not "back". */
export function matchCommand(transcript: string): Command | null {
  const text = norm(transcript)
  for (const [cmd, words] of PATTERNS) if (words.some((w) => text.includes(` ${w} `))) return cmd
  return null
}
