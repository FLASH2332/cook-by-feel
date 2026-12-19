// The merged cook-along for "cook several recipes at once": loads each recipe, builds one recipe from the plan's parts and
// hands it to the Cook page (see lib/cookMany.ts).
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { buildMerged, type Merged } from '../lib/cookMany'
import { loadRun } from '../services/multicook'
import CookPage from './Cook'

export default function CookManyRun() {
  const [run] = useState(loadRun)
  const [merged, setMerged] = useState<Merged | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!run) return
    Promise.all(run.plan.recipes.map(async (r) => {
      const s = await api.getRecipe(r.id)
      if (!s.recipe) throw new Error('One of the recipes is not ready any more.')
      return { id: r.id, recipe: s.recipe, videoUrl: s.videoUrl }
    })).then((sources) => setMerged(buildMerged(run.plan, sources, run.id))).catch((e: Error) => setError(e.message))
  }, [run])

  if (!run) return <main className="cook"><p>No plan yet.</p><Link to="/cook-many">Pick the dishes</Link></main>
  if (error) return <main className="cook"><p className="error">{error}</p><Link to="/cook-many">Back</Link></main>
  if (!merged) return <main className="cook"><p>Getting the recipes…</p></main>
  return <CookPage plan={merged.plan} merged={merged} />
}
