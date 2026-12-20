// How the sous-chef reaches the cook-along: Cook.tsx provides this context. Its tools (lib/cookTools.ts) are built
// on it; the agent reads state() and steps().
import { createContext, useContext } from 'react'
import type { CookController } from './cookActions'
import type { DishContext } from './cookMany'
import type { CookPlan } from './cookState'
import type { Step, Utensil } from '../types'

export interface CookControllerApi extends CookController {
  plan(): CookPlan | null
  setPlan(plan: CookPlan | null): void // a cooking sequence + serve time; fills dish, serve_at, projected_finish, behind_s
  steps(): Step[]                      // in cooking order (step 1 = steps()[0])
  playVideo(from_s: number): string    // the video from this time to the end of that step; what happened
  pictures(name: string): Promise<string> // show reference pictures of an ingredient or utensil
  ask(question: string): Promise<string>  // answer from the recipe, what was said and the video (POST /chat)
  swaps(ingredient: string): string    // the recipe's checked substitutes for an ingredient, as text
  rescue(problem: string): Promise<string> // fixes for a cooking mistake, shown in a sheet (POST /rescue); what they are
  utensils?(): Pick<Utensil, 'name'>[] // the recipe's utensils, for "How do I do this?"
  recipes?(): DishContext[] | undefined // cooking several recipes at once: each dish and its step ids in order (sent to /assist)
}

export const CookControllerContext = createContext<CookControllerApi | null>(null)
export const useCookController = () => useContext(CookControllerContext)!
