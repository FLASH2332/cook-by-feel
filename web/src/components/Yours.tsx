// Your version over the cook's: edit in place (pencil), see and restore her original, notes, family adjustments.
import { useContext, useState } from 'react'
import { api } from '../api'
import type { Adjusted, Lang, Recipe, Step, YourIngredient, YourStep } from '../types'
import { household, metric, stepText } from './format'
import { pctText, YoursContext } from './personal'
import './Yours.css'

const FIELD = { en: 'text_en', hi: 'text_hi', ta: 'text_ta' } as const

const changes = (r: Recipe) =>
  r.ingredients.filter((i: YourIngredient) => i.yours?.amount || i.note).length +
  r.steps.reduce((n, s: YourStep) => n + Object.keys(s.yours ?? {}).length + (s.note ? 1 : 0), 0)

export function YoursBar({ recipe, paatis, setPaatis }: { recipe: Recipe; paatis: boolean; setPaatis: (v: boolean) => void }) {
  const n = changes(recipe)
  if (!n) return <p className="muted yours-hint">Tap ✎ on a step or an ingredient to make it your own. The original is always kept.</p>
  return (
    <div className="yours-bar" role="group" aria-label="Whose version">
      <span><b>{n}</b> change{n > 1 ? 's' : ''} of yours</span>
      <div className="lang-toggle">
        <button aria-pressed={!paatis} onClick={() => setPaatis(false)}>Your version</button>
        <button aria-pressed={paatis} onClick={() => setPaatis(true)}>The original</button>
      </div>
    </div>
  )
}

function AdjustedChip({ adjusted, what }: { adjusted?: Adjusted; what: string }) {
  const { reload, canEdit } = useContext(YoursContext)
  if (!adjusted) return null
  const undo = async () => { for (const id of adjusted.ids) await api.updateLearned(id, { status: 'proposed' }); reload() }
  return (
    <span className="chip chip-adjusted" title={`${what} changed by what your family told us after cooking`}>
      adjusted for your family ({pctText(adjusted.pct)}){canEdit && <> · <button className="link-btn" onClick={undo}>undo</button></>}
    </span>
  )
}

function Mine({ original, editId }: { original: string; editId: string }) {
  const { recipeId, reload } = useContext(YoursContext)
  const [open, setOpen] = useState(false)
  return (
    <p className="yours-line">
      <span className="chip chip-yours">changed by you</span>
      <button className="link-btn" onClick={() => setOpen(!open)}>{open ? 'hide' : 'see'} original</button>
      <button className="link-btn" onClick={async () => { await api.revertEdit(recipeId, editId); reload() }}>back to original</button>
      {open && <span className="yours-original" lang="ta">Original: {original}</span>}
    </p>
  )
}

function NoteLine({ text }: { text: string }) {
  return <p className="yours-note"><span aria-hidden>✎</span> {text}</p>
}

export function IngredientYours({ i }: { i: YourIngredient }) {
  const { recipeId, reload, paatis, canEdit } = useContext(YoursContext)
  const a = i.amount
  // The form edits the amount before any family adjustment (the adjustment is applied on top again).
  const base = (v: number | null) => (v === null ? '' : String(Math.round(v / (1 + (a.adjusted?.pct ?? 0) / 100) * 100) / 100))
  const [editing, setEditing] = useState(false)
  const [min, setMin] = useState(base(a.min))
  const [max, setMax] = useState(base(a.max))
  const [unit, setUnit] = useState(a.unit ?? 'g')
  const [note, setNote] = useState(i.note?.text ?? '')
  const [error, setError] = useState('')
  async function save() {
    const lo = Number(min), hi = Number(max || min)
    setError('')
    try {
      if (String(lo) !== base(a.min) || String(hi) !== base(a.max) || unit !== a.unit)
        await api.saveEdit(recipeId, { target: 'ingredient', id: i.id, field: 'amount', value: { min: lo, max: hi, unit: unit.trim() } })
      if (note.trim() && note.trim() !== i.note?.text) await api.saveEdit(recipeId, { target: 'note', id: i.id, field: 'text', value: note.trim() })
    } catch (e) { return setError((e as Error).message) }
    setEditing(false)
    reload()
  }
  const orig = i.yours?.amount?.original
  return (
    <>
      {orig && !paatis && canEdit && <Mine editId={i.yours!.amount!.id}
        original={[orig.phrase, household(orig), metric(orig)].filter(Boolean).join(' · ') || 'not measured'} />}
      <AdjustedChip adjusted={a.adjusted} what={i.name} />
      {i.note && <NoteLine text={i.note.text} />}
      {!paatis && canEdit && (editing ? (
        <form className="yours-form" onSubmit={(e) => { e.preventDefault(); void save() }}>
          <div className="yf-row">
            <label><span>From</span><input type="number" inputMode="decimal" step="any" min="0" value={min} onChange={(e) => setMin(e.target.value)} required autoFocus /></label>
            <label><span>to</span><input type="number" inputMode="decimal" step="any" min="0" value={max} onChange={(e) => setMax(e.target.value)} /></label>
            <label><span>unit</span><input value={unit} onChange={(e) => setUnit(e.target.value)} required /></label>
          </div>
          <label><span>Your note</span><input value={note} onChange={(e) => setNote(e.target.value)} placeholder="e.g. Use the dark paagu vellam" /></label>
          {error && <p className="error" role="alert">{error}</p>}
          <div className="yf-actions"><button className="btn">Save mine</button><button type="button" className="btn btn-quiet" onClick={() => setEditing(false)}>Cancel</button></div>
        </form>
      ) : <button className="pencil" onClick={() => setEditing(true)} aria-label={`Edit ${i.name}`}>✎ edit</button>)}
    </>
  )
}

export function StepYours({ s, lang }: { s: Step; lang: Lang }) {
  const { recipeId, reload, paatis, canEdit } = useContext(YoursContext)
  const step = s as YourStep
  const field = FIELD[lang]
  const [editing, setEditing] = useState(false)
  const [text, setText] = useState(stepText(s, lang))
  const [note, setNote] = useState(step.note?.text ?? '')
  const [error, setError] = useState('')
  async function save() {
    setError('')
    try {
      if (text.trim() && text.trim() !== stepText(s, lang)) await api.saveEdit(recipeId, { target: 'step', id: s.id, field, value: text.trim() })
      if (note.trim() && note.trim() !== step.note?.text) await api.saveEdit(recipeId, { target: 'note', id: s.id, field: 'text', value: note.trim() })
    } catch (e) { return setError((e as Error).message) }
    setEditing(false)
    reload()
  }
  const mine = step.yours?.[field]
  return (
    <>
      {mine && !paatis && canEdit && <Mine editId={mine.id} original={mine.original || '(no text in this language)'} />}
      <AdjustedChip adjusted={step.adjusted} what="This step's time" />
      {step.note && <NoteLine text={step.note.text} />}
      {!paatis && canEdit && (editing ? (
        <form className="yours-form" onSubmit={(e) => { e.preventDefault(); void save() }}>
          <label><span>Step in your words</span><textarea lang={lang} rows={3} value={text} onChange={(e) => setText(e.target.value)} autoFocus /></label>
          <label><span>Your note</span><input value={note} onChange={(e) => setNote(e.target.value)} placeholder="e.g. Our cooker needs 6 whistles" /></label>
          {error && <p className="error" role="alert">{error}</p>}
          <div className="yf-actions"><button className="btn">Save mine</button><button type="button" className="btn btn-quiet" onClick={() => setEditing(false)}>Cancel</button></div>
        </form>
      ) : <button className="pencil" onClick={() => { setText(stepText(s, lang)); setEditing(true) }} aria-label="Edit this step">✎ edit</button>)}
    </>
  )
}
