// One source of truth for "selected evidence". Recipe mounts the provider; any row calls select(); ProofPane reads proof.
// Cook (or anything else showing a recipe) can mount the same provider.
import { createContext, useContext, useMemo, useState, type ReactNode } from 'react'
import type { Recipe } from '../types'
import { selectProof, type Proof, type Selection } from './proof'

interface ProofApi { enabled: boolean; selected: Selection | null; proof: Proof | null; select: (s: Selection | null) => void }
const ProofContext = createContext<ProofApi | null>(null)

export function ProofProvider({ recipe, enabled = true, children }: { recipe: Recipe; enabled?: boolean; children: ReactNode }) {
  const [selected, select] = useState<Selection | null>(null)
  const api = useMemo(() => ({ enabled, selected, select, proof: selectProof(recipe, selected) }), [recipe, enabled, selected])
  return <ProofContext.Provider value={api}>{children}</ProofContext.Provider>
}

/** null outside a ProofProvider (rows then behave as before). */
export const useProof = () => useContext(ProofContext)
