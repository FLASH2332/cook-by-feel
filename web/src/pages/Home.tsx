import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { Library, useLibrary } from '../components/Library'
import './Home.css'

const Paths = ({ minutes }: { minutes: number }) => (
  <nav className="home-paths" aria-label="Start">
    <Link className="path path-upload" to="/upload">
      <strong>Upload a cooking video</strong>
      <span>An .mp4 or .mov up to {minutes} minutes. We listen, watch and write the recipe.</span>
    </Link>
    <Link className="path path-live" to="/live">
      <strong>Record Paati cooking live</strong>
      <span>She gets asked short questions while she cooks, one at a time.</span>
    </Link>
  </nav>
)

const Teaser = () => (
  <figure className="andaaz-line home-teaser" aria-label="konjam nei became 13 to 26 grams of ghee">
    <span className="phrase" lang="ta">konjam nei</span>
    <span className="dots" aria-hidden />
    <span className="measure">13–26 g</span>
    <figcaption>“A little ghee”, as she said it, became a range of grams you can weigh.</figcaption>
  </figure>
)

export default function Home() {
  const [minutes, setMinutes] = useState(30) // the API's MAX_VIDEO_MINUTES, as the Upload page shows
  useEffect(() => { api.config().then((c) => setMinutes(c.maxVideoMinutes)).catch(() => {}) }, [])
  const items = useLibrary()
  // Samples other people may try don't make someone "returning": a new guest still needs to learn what this is.
  const returning = !!items && items.length > 0 && (api.demo || items.some((r) => !r.demo))
  const demo = api.demo && (
    <p className="home-demo">
      No video handy? <Link to="/recipe/demo-pongal">Open the sakkarai pongal demo recipe</Link>. Or <Link to="/recipe/demo-feast">a video with three dishes</Link>.
    </p>
  )
  const many = <p className="home-demo"><Link to="/cook-many">Cook several dishes at once</Link>: one plan that uses every waiting minute.</p>
  // Someone with recipes wants them first; someone new wants to know what this is.
  if (returning) return (
    <main className="home home-returning">
      <Library items={items} limit={3} title="Your recipes" />
      {many}
      <h2 className="home-new">Add another recipe</h2>
      <Paths minutes={minutes} />
      <Teaser />
      {demo}
    </main>
  )
  return (
    <main className="home">
      <h1 className="home-title">Cook Paati's food the way she does, from one video of her cooking by eye.</h1>
      <p className="home-lede">
        Andaaz turns her handfuls and pinches into amounts you can measure, then asks Paati to check them.
      </p>
      <Teaser />
      <Paths minutes={minutes} />
      {items && items.length > 0 && <><Library items={items} limit={3} title="Try one of these" />{many}</>}
      {demo}
    </main>
  )
}
