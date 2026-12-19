// Fill a Swiggy Instamart cart with what a recipe needs. Andaaz searches and adds; the person pays in Swiggy.
import { useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api } from '../api'
import { GroceryLinks } from '../components/GroceryLinks'
import { useAccount } from '../lib/useAccount'
import { onOAuthReturn } from '../services/account'
import * as g from '../services/grocery'
import type { Plan } from '../types'
import './Groceries.css'

const KEEP = 'andaaz-grocery-q'   // the recipe in the address, kept while the person is away signing in at Swiggy
const rupees = (n: number | null) => (n === null ? '' : `Rs ${Math.round(n)}`)
const NOTE: Record<string, string> = { skip: 'you have it', have: 'in your photo', check: 'check at home', avoid: 'you asked to avoid it' }

async function toJpeg(file: File): Promise<string> {
  const img = await createImageBitmap(file)
  const k = Math.min(1, 1280 / Math.max(img.width, img.height))
  const canvas = document.createElement('canvas')
  canvas.width = Math.round(img.width * k); canvas.height = Math.round(img.height * k)
  canvas.getContext('2d')!.drawImage(img, 0, 0, canvas.width, canvas.height)
  return canvas.toDataURL('image/jpeg', 0.82).split(',')[1]
}

/** Guests: the shopping list and the search links, no cart. */
function GuestView({ ids, servings }: { ids: string[]; servings: string }) {
  const account = useAccount()
  const [plan, setPlan] = useState<Plan | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => {
    (async () => {
      const r = await api.getRecipe(ids[0])
      setPlan(await api.plan(ids[0], Number(servings) || r.recipe?.servings || 4, new Date().toISOString()))
    })().catch((e: Error) => setError(e.message))
  }, [ids[0], servings])
  return (
    <main className="groceries">
      <h1>Groceries</h1>
      <p className="note">Sign in to have Andaaz fill a Swiggy cart for you. Meanwhile, here is the list.</p>
      <button className="btn btn-primary" onClick={() => account.signIn()}>Sign in</button>
      {error && <p className="error" role="alert">{error}</p>}
      {plan && <section><h2>{plan.recipe.title} for {plan.recipe.servings}</h2>
        <ul>{plan.shopping.map((s) => <li key={s.name}>{s.name}: {s.metric ?? s.amount}</li>)}</ul>
        <GroceryLinks items={plan.shopping} ingredients={plan.recipe.ingredients} /></section>}
    </main>
  )
}

export default function Groceries() {
  const account = useAccount()
  const [params] = useSearchParams()
  const saved = useRef(sessionStorage.getItem(KEEP))
  const [ids] = useState(() => (params.get('recipe') || new URLSearchParams(saved.current ?? '').get('recipe') || '').split(',').filter(Boolean))
  const [servings, setServings] = useState(params.get('servings') ?? new URLSearchParams(saved.current ?? '').get('servings') ?? '')
  const [connected, setConnected] = useState<boolean | null>(null)
  const [addrs, setAddrs] = useState<g.Address[]>([])
  const [addr, setAddr] = useState('')
  const [text, setText] = useState('')
  const [photo, setPhoto] = useState<string | undefined>()
  const [items, setItems] = useState<g.Need[] | null>(null)
  const [understood, setUnderstood] = useState<g.Understood | null>(null)
  const [matches, setMatches] = useState<Record<string, g.Match>>({})
  const [pickIdx, setPickIdx] = useState<Record<string, number>>({})   // -1 = leave it out
  const [packs, setPacks] = useState<Record<string, number>>({})
  const [progress, setProgress] = useState<[number, number] | null>(null)
  const [result, setResult] = useState<g.CartResult | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const canBuy = api.demo || account.kind !== 'guest'

  const fail = (e: unknown) => {
    if (g.needsReconnect(e)) { setConnected(false); setError('Connect Swiggy again to continue.') } else setError((e as Error).message)
  }
  const loadAddresses = () => g.addresses().then((a) => { setAddrs(a.addresses); setAddr(a.default ?? a.addresses[0]?.id ?? '') }).catch(fail)

  useEffect(() => {
    if (!canBuy) return
    g.status().then((s) => { setConnected(s.connected); if (s.connected) loadAddresses() }).catch(fail)
  }, [canBuy])

  useEffect(() => onOAuthReturn('swiggy', (p) => {
    const code = p.get('code'), state = p.get('state') ?? ''
    if (!code) { setError(p.get('error_description') ?? 'Swiggy did not connect. You can try again.'); return }
    g.finishConnect(code, state).then(() => { setConnected(true); return loadAddresses() }).catch(fail)
  }), [])

  const connect = async () => {
    setError(null); setBusy(true)
    try {
      const url = await g.connect()
      if (!url) { setConnected(true); await loadAddresses(); return }
      sessionStorage.setItem(KEEP, `recipe=${ids.join(',')}&servings=${servings}`)
      window.location.assign(url)
    } catch (e) { fail(e) } finally { setBusy(false) }
  }

  const makeList = async () => {
    setError(null); setBusy(true); setItems(null); setMatches({}); setResult(null)
    try {
      const n = Number(servings)
      const r = await g.needs({ recipes: ids.map((id) => ({ id, servings: n >= 1 ? n : undefined })), text: text.trim() || undefined, imageBase64: photo })
      setItems(r.items); setUnderstood(r.understood)
    } catch (e) { fail(e) } finally { setBusy(false) }
  }

  const patch = (id: string, change: Partial<g.Need>) => setItems((xs) => xs && xs.map((x) => (x.id === id ? { ...x, ...change } : x)))

  const find = async () => {
    const run = (items ?? []).filter((i) => i.tick)
    setError(null); setBusy(true); setMatches({}); setPickIdx({}); setPacks({}); setProgress([0, run.length])
    try {
      let done = 0
      for (const group of g.batches(run)) {
        let todo = group
        while (todo.length) {
          const r = await g.search(addr, todo, { avoid: understood?.avoid ?? [], prefer: understood?.prefer ?? [] })
          for (const m of r.results) {
            setMatches((x) => ({ ...x, [m.id]: m }))
            setPickIdx((x) => ({ ...x, [m.id]: m.status === 'sure' ? 0 : m.status === 'none' ? -1 : -2 }))
            setPacks((x) => ({ ...x, [m.id]: m.choices[0]?.packs ?? 1 }))
          }
          done += r.results.length
          setProgress([done, run.length])
          if (!r.results.length) break
          todo = todo.filter((i) => r.pending.includes(i.id))
        }
      }
    } catch (e) { fail(e) } finally { setBusy(false); setProgress(null) }
  }

  const chosen = (items ?? []).filter((i) => i.tick && matches[i.id]).flatMap((i) => {
    const m = matches[i.id], k = pickIdx[i.id]
    const c = k >= 0 ? m.choices[k] : undefined
    return c ? [{ need: i, c, qty: packs[i.id] ?? c.packs }] : []
  })
  const unanswered = Object.keys(matches).filter((id) => pickIdx[id] === -2)

  const add = async () => {
    setError(null); setBusy(true)
    try { setResult(await g.addToCart(addr, chosen.map((x) => ({ spinId: x.c.spinId, skuId: x.c.skuId, quantity: x.qty, name: x.c.name })))) }
    catch (e) { fail(e) } finally { setBusy(false) }
  }
  const takeBack = async () => {
    setBusy(true)
    try { setResult(await g.undo(addr)) } catch (e) { fail(e) } finally { setBusy(false) }
  }

  if (!ids.length) return <main className="groceries"><h1>Groceries</h1><p>Open a recipe and choose Groceries. <Link to="/">Home</Link></p></main>
  if (!canBuy && !account.loading) return <GuestView ids={ids} servings={servings} />

  return (
    <main className="groceries">
      <h1>Groceries{api.demo && <span className="chip chip-plain"> Demo data</span>}</h1>
      <p className="note note-leaf">Andaaz searches Swiggy Instamart and puts things in your cart. It never orders or pays: you do that in Swiggy.</p>
      {error && <p className="error" role="alert">{error}</p>}

      {connected === false && (<section>
        <h2>Connect Swiggy</h2>
        <p>You will sign in on Swiggy's own page with your phone number and a code. Andaaz never sees them.</p>
        <button className="btn btn-primary" onClick={connect} disabled={busy}>Connect Swiggy</button>
      </section>)}

      {connected && !result && (<>
        <section>
          <h2>What are we buying?</h2>
          <label className="field">Delivery address
            <select value={addr} onChange={(e) => setAddr(e.target.value)}>
              {!addrs.length && <option value="">Loading your addresses…</option>}
              {addrs.map((a) => <option key={a.id} value={a.id}>{a.tag ? `${a.tag}: ` : ''}{a.address}</option>)}
            </select>
          </label>
          <label className="field">Servings (leave empty for the recipe's own)
            <input type="number" min={1} max={60} value={servings} onChange={(e) => setServings(e.target.value)} />
          </label>
          <label className="field">Anything to leave out or prefer?
            <textarea value={text} maxLength={400} placeholder="We have salt and rice, no nuts, organic if possible" onChange={(e) => setText(e.target.value)} />
          </label>
          <label className="btn btn-quiet">{photo ? 'Photo added. Choose another' : 'Add a photo of your pantry (optional)'}
            <input type="file" accept="image/*" capture="environment" hidden onChange={async (e) => { const f = e.target.files?.[0]; if (f) setPhoto(await toJpeg(f)) }} />
          </label>{' '}
          <button className="btn btn-primary" onClick={makeList} disabled={busy || !addr}>Make my list</button>
          <button className="btn btn-quiet" onClick={() => g.disconnect().then(() => setConnected(false))}>Disconnect Swiggy</button>
        </section>

        {items && (<section>
          <h2>Your list</h2>
          {understood && (understood.avoid.length > 0 || understood.prefer.length > 0 || understood.notes) && (
            <p className="note">I understood: {understood.avoid.length > 0 && <>avoid <b>{understood.avoid.join(', ')}</b>. </>}
              {understood.prefer.length > 0 && <>Prefer <b>{understood.prefer.join(', ')}</b>. </>}{understood.notes}
              {understood.source === 'keywords' && <span className="muted"> (read by simple rules)</span>} Untick anything that is wrong below.</p>)}
          <ul className="g-list">
            {items.map((i) => (
              <li key={i.id} className="g-row">
                <label><input type="checkbox" checked={i.tick} onChange={(e) => patch(i.id, { tick: e.target.checked })} />
                  <b>{i.name}</b> <span className="muted">{i.amount}</span>
                  {i.note && <span className="chip chip-plain">{NOTE[i.note]}</span>}</label>
                {i.tick && i.qty !== null && (
                  <label>Amount ({i.unit === 'pc' ? 'pieces' : i.unit}) <input className="g-qty" type="number" min={1} value={i.qty}
                    onChange={(e) => patch(i.id, { qty: Math.max(1, Number(e.target.value) || 1) })} /></label>)}
              </li>))}
          </ul>
          <p><button className="btn btn-primary" onClick={find} disabled={busy || !items.some((i) => i.tick)}>Find products on Swiggy</button>
            {progress && <span role="status" className="muted"> Searching {progress[0]} of {progress[1]}…</span>}</p>
        </section>)}

        {Object.keys(matches).length > 0 && (<section>
          <h2>Review</h2>
          {unanswered.length > 0 && <p className="note">{unanswered.length} question{unanswered.length > 1 ? 's' : ''} first. Anything you leave unanswered is not added.</p>}
          <ul className="g-list">
            {[...Object.values(matches)].sort((a, b) => Number(b.status === 'ask') - Number(a.status === 'ask')).map((m) => {
              const need = items!.find((i) => i.id === m.id)!
              return (
                <li key={m.id} className={`g-row${m.status === 'ask' ? ' g-ask' : ''}`}>
                  <b>{need.name} <span className="muted">{need.amount}</span></b>
                  {m.status === 'none' && <p className="muted">{m.reason} {m.ideas.length > 0 && <>The recipe allows: {m.ideas.join(', ')}.</>}</p>}
                  {m.status === 'ask' && <p className="muted">{m.reason}</p>}
                  {m.choices.map((c, k) => (m.status === 'sure' && k > 0 ? null : (
                    <label key={c.spinId} className="g-choice">
                      {m.status === 'ask' && <input type="radio" name={m.id} checked={pickIdx[m.id] === k} onChange={() => { setPickIdx({ ...pickIdx, [m.id]: k }); setPacks({ ...packs, [m.id]: c.packs }) }} />}
                      {c.image && <img src={c.image} alt="" loading="lazy" />}
                      <span>{c.name}<br /><span className="muted">{c.pack} {rupees(c.price)}</span></span>
                    </label>)))}
                  {m.status === 'ask' && <label className="g-choice"><input type="radio" name={m.id} checked={pickIdx[m.id] === -1} onChange={() => setPickIdx({ ...pickIdx, [m.id]: -1 })} /> Leave this one out</label>}
                  {pickIdx[m.id] >= 0 && (
                    <label>Packs <select value={packs[m.id]} onChange={(e) => setPacks({ ...packs, [m.id]: Number(e.target.value) })}>
                      {Array.from({ length: m.choices[pickIdx[m.id]].max }, (_, n) => n + 1).map((n) => <option key={n}>{n}</option>)}</select>
                      <span className="muted"> {rupees((m.choices[pickIdx[m.id]].price ?? 0) * (packs[m.id] ?? 1))}</span></label>)}
                </li>)
            })}
          </ul>
          <div className="g-bar">
            <b>Estimate: Rs {g.estimate(chosen.map((x) => ({ ...x.c, total: (x.c.price ?? 0) * x.qty })))}</b>
            <button className="btn btn-primary" onClick={add} disabled={busy || !chosen.length || progress !== null}>
              Add {chosen.length} items to my Swiggy cart</button>
          </div>
        </section>)}
      </>)}

      {result && (<section>
        <h2>{result.note ? 'Done' : 'Your Swiggy cart'}</h2>
        {result.note && <p>{result.note}</p>}
        <ul className="g-list">
          {result.items.map((r) => <li key={r.spinId} className="g-row"><b>{r.name}</b>{' '}
            {r.status === 'added' ? <span className="chip chip-leaf">added {r.got}</span>
              : r.status === 'capped' ? <span className="chip chip-chilli">only {r.got} of {r.wanted} could be added</span>
              : <span className="chip chip-chilli">out of stock, not added</span>}</li>)}
        </ul>
        {result.notes?.map((n) => <p key={n} className="muted">{n}</p>)}
        {result.problem && <p className="error">{result.problem}</p>}
        <p className="note">Andaaz does not order or pay. Open Swiggy to check the cart, remove anything you do not want, and pay there.</p>
        <p><a className="btn btn-primary" href={result.openUrl} target="_blank" rel="noopener noreferrer">Open Swiggy to review and pay</a>{' '}
          <button className="btn btn-quiet" onClick={takeBack} disabled={busy}>Undo: remove what Andaaz added</button>{' '}
          <button className="btn btn-quiet" onClick={() => setResult(null)}>Back to the list</button></p>
      </section>)}
    </main>
  )
}
