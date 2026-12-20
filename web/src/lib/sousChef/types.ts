// Wire types of POST /recipes/{id}/assist: one step of the sous-chef's agent loop. Messages are Bedrock Converse's
// shape (the backend maps it per provider); the phone keeps the conversation and runs the tool calls.
import type { CookState } from '../cookActions'
import type { Args, InputSchema } from '../uiTools'
import type { Lang } from '../../types'

export type Block =
  | { text: string }
  | { toolUse: { toolUseId: string; name: string; input: Args; signature?: string } } // signature: Gemini's, kept as is
  | { toolResult: { toolUseId: string; content: { text: string }[]; status?: 'error' } }
export interface Message { role: 'user' | 'assistant'; content: Block[] }
export interface ToolSpec { name: string; description: string; inputSchema: { json: InputSchema } }
export interface Call { id: string; name: string; input: Args }

export interface SousRequest {
  messages: Message[]             // the conversation so far, ending with the cook's turn or tool results
  tools: ToolSpec[]               // what the UI can do right now (lib/uiTools.ts)
  lang: Lang
  state: CookState
  dish: string | null
  order: string[]                 // step ids in cooking order (a plan can reorder them)
  recipes?: { id: string; dish: string; servings: number; stepIds: string[] }[] // cooking several recipes at once: every dish, so the answer covers them all
  said: { text: string; ago_s: number }[] // what the phone already said, so the model doesn't repeat it
  direct?: boolean                // typed or push-to-talk: surely for the sous-chef, so it always answers
  localNow: string                // the phone's local time with its UTC offset, for deadlines like "guests at 7"
}

export interface SousReply {
  message: Message                // the assistant turn, to send back next time
  text: string | null             // to say (null after a hold: the hold says why)
  calls: Call[]                   // to run now
  held: (Call & { why: string })[]     // time said no: run only if the cook says yes
  rejected: (Call & { why: string })[] // arguments the backend refused; the model gets the reason
  notes: string[]                 // time notes on calls that run ("the dal timer keeps running")
  warnings: string[]              // safety warnings on what was said
}
