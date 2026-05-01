import { useState } from 'react'
import { useAuth } from '../auth.jsx'

export default function Register({ onSwitch }) {
  const { register } = useAuth()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [name, setName] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)

  const submit = async (e) => {
    e.preventDefault()
    setErr('')
    setBusy(true)
    try {
      await register(email, password, name || null)
    } catch (ex) {
      setErr(ex.message || 'Registration failed')
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="card auth-card" onSubmit={submit}>
      <h2>Create your account</h2>
      <p className="muted">Get a free workspace and start processing.</p>
      <label>
        Full name <span className="muted">(optional)</span>
        <input value={name} onChange={(e) => setName(e.target.value)} />
      </label>
      <label>
        Email
        <input
          type="email" required autoComplete="email"
          value={email} onChange={(e) => setEmail(e.target.value)}
        />
      </label>
      <label>
        Password <span className="muted">(min 8 chars)</span>
        <input
          type="password" required minLength={8} autoComplete="new-password"
          value={password} onChange={(e) => setPassword(e.target.value)}
        />
      </label>
      {err && <div className="error">{err}</div>}
      <button className="primary" disabled={busy}>{busy ? 'Creating…' : 'Create account'}</button>
      <p className="switch">
        Already have an account? <button type="button" className="link" onClick={onSwitch}>Sign in</button>
      </p>
    </form>
  )
}
