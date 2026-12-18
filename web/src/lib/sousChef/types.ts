// Wire types of POST /recipes/{id}/assist, on top of the contract in ../cookActions.ts (which they don't change).
import type { AssistReply, CookAction, CookState } from '../cookActions'
import type { Lang } from '../../types'

export interface Turn { cook: string; chef: string | null }

export interface SousRequest {
  utterance: string
  lang: Lang
  state: CookState
  history: Turn[]
  dish: string | null
  localNow: string                // the phone's local time with its UTC offset, for deadlines like "guests at 7"
}

export interface SousReply extends AssistReply {
  held: CookAction[]              // time said no: run only if the cook says yes
  deadline_at: string | null      // a deadline the cook mentioned; used as serve_at when the plan has none
}
