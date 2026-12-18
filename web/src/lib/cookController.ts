// Minimal placeholder so the sous-chef builds on its own; the Cook rewrite owns this file (integrator reconciles).
import { createContext } from 'react'
import type { CookController } from './cookActions'

export const CookControllerContext = createContext<CookController | null>(null)
