import type { Ingredient, Question, RecipeState } from '../types'

const STATUS: Record<Question['status'], string> = {
  open: 'not asked yet', asked: 'waiting for Paati', answered: 'confirmed by Paati', skipped: 'skipped',
}

const shareUrl = (token: string) =>
  `https://wa.me/?text=${encodeURIComponent(`${location.origin}${location.pathname}#/ask/${token}`)}`

export function Questions({ state, ingredients }: { state: RecipeState; ingredients: Ingredient[] }) {
  const qs = state.recipe!.questions
  if (!qs.length) return null
  const token = (id: string) => state.askLinks?.find((l) => l.questionId === id)?.token
  return (
    <section id="questions">
      <h2>Questions for Paati</h2>
      <p className="muted">She answers from a link on her phone, by voice or text. Her answers replace our estimates.</p>
      <ul className="questions">
        {qs.map((q) => {
          const t = q.status !== 'answered' && q.status !== 'skipped' ? token(q.id) : undefined
          const ing = ingredients.find((i) => i.id === q.ingredient_id)
          return (
            <li key={q.id}>
              <p className="q-text">{q.text_en} <span lang="ta" className="muted">{q.text_ta}</span></p>
              <p className="step-meta">
                <span className={`chip ${q.status === 'answered' ? 'chip-leaf' : 'chip-plain'}`}>{STATUS[q.status]}</span>
                {ing && <span className="muted">about {ing.name}</span>}
              </p>
              {q.answer && <p className="quote" lang="ta">Paati: “{q.answer}”</p>}
              {t && <a className="btn btn-quiet wa" href={shareUrl(t)} target="_blank" rel="noreferrer">Send to Paati on WhatsApp</a>}
            </li>
          )
        })}
      </ul>
    </section>
  )
}
