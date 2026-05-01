import { useState } from 'react'
import { useAuth } from './auth.jsx'
import Login from './components/Login.jsx'
import Register from './components/Register.jsx'
import Dashboard from './components/Dashboard.jsx'

export default function App() {
  const { user, loading, logout } = useAuth()
  const [view, setView] = useState('login') // 'login' | 'register'

  if (loading) {
    return <div className="centered"><div className="spinner" /></div>
  }

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <span className="brand-mark">MP</span>
          <span>MPaaS</span>
          <span className="brand-sub">Media Processing as a Service</span>
        </div>
        {user && (
          <div className="user-chip">
            <span className="user-email">{user.email}</span>
            <button className="ghost" onClick={logout}>Sign out</button>
          </div>
        )}
      </header>
      <main className="main">
        {!user ? (
          view === 'login' ? (
            <Login onSwitch={() => setView('register')} />
          ) : (
            <Register onSwitch={() => setView('login')} />
          )
        ) : (
          <Dashboard />
        )}
      </main>
      <footer className="footer">
        <span>Built with FastAPI · Celery · RabbitMQ · Redis · MinIO · React</span>
      </footer>
    </div>
  )
}
