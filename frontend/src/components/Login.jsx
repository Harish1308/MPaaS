import { useState } from 'react'
import { useAuth } from '../auth.jsx'

export default function Login({ onSwitch }) {
  const { login } = useAuth()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)

  const submit = async (e) => {
    e.preventDefault()
    setErr('')
    setBusy(true)
    try {
      await login(email, password)
    } catch (ex) {
      setErr(ex.message || 'Login failed')
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="card auth-card" onSubmit={submit}>
      <h2>Welcome back</h2>
      <p className="muted">Sign in to orchestrate your media pipelines.</p>
      <label>
        Email
        <input
          type="email" required autoComplete="email"
          value={email} onChange={(e) => setEmail(e.target.value)}
        />
      </label>
      <label>
        Password
        <input
          type="password" required autoComplete="current-password"
          value={password} onChange={(e) => setPassword(e.target.value)}
        />
      </label>
      {err && <div className="error">{err}</div>}
      <button className="primary" disabled={busy}>{busy ? 'Signing in…' : 'Sign in'}</button>
      <p className="switch">
        New here? <button type="button" className="link" onClick={onSwitch}>Create an account</button>
      </p>
    </form>
  )
}
