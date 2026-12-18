// How the sous-chef reaches the cook-along: Cook.tsx provides this context; the agent reads state() and calls run().
import { createContext, useContext } from 'react'
import type { CookController } from './cookActions'
import type { CookPlan } from './cookState'

export interface CookControllerApi extends CookController {
  plan(): CookPlan | null
  setPlan(plan: CookPlan | null): void // a cooking sequence + serve time; fills dish, serve_at, projected_finish, behind_s
}

export const CookControllerContext = createContext<CookControllerApi | null>(null)
export const useCookController = () => useContext(CookControllerContext)!
