import { HashRouter, Link, Route, Routes } from 'react-router-dom'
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

// Hash routes so any static host (Amplify, S3) serves deep links without rewrites.
export default function App() {
  return (
    <HashRouter>
      {api.demo && <div className="demo-banner">Demo data: no video is processed, answers are canned.</div>}
      <nav className="top-nav"><Link to="/">Andaaz</Link><Link to="/family">What I've learned</Link></nav>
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
      </Routes>
    </HashRouter>
  )
}
