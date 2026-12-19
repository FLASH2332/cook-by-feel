import { useEffect } from 'react'
import { HashRouter, Link, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import { api } from './api'
import Ask from './pages/Ask'
import Cook from './pages/Cook'
import Family from './pages/Family'
import Home from './pages/Home'
import Live from './pages/Live'
import Pantry from './pages/Pantry'
import Plan from './pages/Plan'
import Planner from './pages/Planner'
import Recipe from './pages/Recipe'
import Together from './pages/Together'
import Upload from './pages/Upload'
import { ElderToggle } from './components/ElderToggle'
import { useElderRoot } from './lib/elder'
import { registerTool } from './lib/uiTools'

const PAGES: Record<string, string> = { home: '/', upload: '/upload', live: '/live', family: '/family', planner: '/planner',
  pantry: '/pantry', recipe: '/recipe/:id', plan: '/recipe/:id/plan', cook: '/recipe/:id/cook', together: '/recipe/:id/together' }

/** The app shell's tool: go to a page (the recipe pages are the current recipe's). */
function NavTools() {
  const navigate = useNavigate(), { pathname } = useLocation()
  const id = pathname.match(/^\/recipe\/([^/]+)/)?.[1]
  useEffect(() => registerTool({
    name: 'navigate', description: 'Open another page of the app. recipe, plan, cook and together are for the current recipe.',
    inputSchema: { type: 'object', properties: { page: { type: 'string', enum: Object.keys(PAGES) } }, required: ['page'] },
    execute: (a) => {
      const path = PAGES[a.page as string]
      if (path.includes(':id') && !id) throw new Error('No recipe is open.')
      navigate(path.replace(':id', id ?? ''))
      return `Opened ${a.page}.`
    },
  }), [navigate, id])
  return null
}

// Hash routes so any static host (Amplify, S3) serves deep links without rewrites.
export default function App() {
  useElderRoot()
  return (
    <HashRouter>
      <NavTools />
      {api.demo && <div className="demo-banner">Demo data: no video is processed, answers are canned.</div>}
      <nav className="top-nav"><Link to="/">Andaaz</Link><Link to="/family">What I've learned</Link><ElderToggle /></nav>
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/upload" element={<Upload />} />
        <Route path="/live" element={<Live />} />
        <Route path="/recipe/:id" element={<Recipe />} />
        <Route path="/recipe/:id/plan" element={<Plan />} />
        <Route path="/recipe/:id/cook" element={<Cook />} />
        <Route path="/recipe/:id/together" element={<Together />} />
        <Route path="/ask/:token" element={<Ask />} />
        <Route path="/family" element={<Family />} />
        <Route path="/planner" element={<Planner />} />
        <Route path="/pantry" element={<Pantry />} />
        <Route path="*" element={<main><h1>Page not found</h1><p><Link to="/">Back to the start</Link></p></main>} />
      </Routes>
    </HashRouter>
  )
}
