import { Library, useLibrary } from '../components/Library'

export default function Recipes() {
  return <main><Library items={useLibrary()} /></main>
}
