import { useState } from 'react'
import { api } from '../api'
import { cognito, devLogin, localApi } from '../lib/auth'
import { useAccount } from '../lib/useAccount'

export default function Account() {
  const a = useAccount()
  const [email, setEmail] = useState('')

  if (a.loading) return <main><h1>Account</h1><p className="muted">One moment…</p></main>
  if (api.demo) {
    return <main><h1>Account</h1><p className="note">Demo mode: there are no accounts, and nothing you do is saved.</p></main>
  }
  if (a.kind !== 'guest') {
    return (
      <main>
        <h1>Account</h1>
        <p>{a.kind === 'local' ? 'Signed in with the local test login as ' : 'Signed in as '}<strong>{a.email}</strong>.</p>
        <p className="muted">Your recipes, family measures and what you taught Andaaz stay with this account on any phone or computer.</p>
        <button className="btn btn-quiet" onClick={() => void a.signOut()}>Sign out</button>
      </main>
    )
  }
  return (
    <main>
      <h1>Account</h1>
      <p className="note">You're trying Andaaz as a guest.</p>
      <h2>As a guest you can</h2>
      <ul>
        <li>open the example recipes and any recipe someone shares with you</li>
        <li>ask questions, cook along and plan a festival on any recipe</li>
        <li>add a couple of videos a day, and ask the sous-chef a limited number of questions a day</li>
      </ul>
      <h2>Only with an account</h2>
      <ul>
        <li>your recipes follow you to another phone or computer</li>
        <li>no daily limits for guests; the recipes you made as a guest move to your account when you sign in</li>
      </ul>
      {cognito ? (
        <button className="btn-primary" onClick={() => void a.signIn()}>Sign in or create an account</button>
      ) : localApi ? (
        <form onSubmit={(e) => { e.preventDefault(); devLogin.set(email.trim()) }}>
          <label className="field">
            <span>Local test login: email <small className="muted">(this computer only, no password; not real sign-in)</small></span>
            <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="off" required />
          </label>
          <button className="btn">Sign in locally</button>
        </form>
      ) : (
        <p className="muted">Signing in is not set up on this server yet. You can keep using Andaaz as a guest.</p>
      )}
    </main>
  )
}
