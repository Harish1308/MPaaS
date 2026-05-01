import { useCallback, useEffect, useRef, useState } from 'react'
import { api, openTaskWebSocket, tokenStore } from '../api.js'
import UploadPanel from './UploadPanel.jsx'
import TaskList from './TaskList.jsx'

export default function Dashboard() {
  const [tasks, setTasks] = useState([])
  const [wsState, setWsState] = useState('connecting')
  const wsRef = useRef(null)

  const refreshTasks = useCallback(async () => {
    try {
      const items = await api.listTasks()
      setTasks(items)
    } catch (e) {
      console.error('listTasks failed', e)
    }
  }, [])

  useEffect(() => { refreshTasks() }, [refreshTasks])

  // Connect WebSocket for live updates.
  useEffect(() => {
    const tk = tokenStore.access
    if (!tk) return
    const ws = openTaskWebSocket(tk)
    wsRef.current = ws

    ws.onopen = () => setWsState('open')
    ws.onclose = () => setWsState('closed')
    ws.onerror = () => setWsState('error')
    ws.onmessage = (msg) => {
      try {
        const evt = JSON.parse(msg.data)
        if (evt.type === 'task.update') {
          setTasks((prev) => {
            const idx = prev.findIndex((t) => t.id === evt.task_id)
            if (idx === -1) {
              // Brand-new task; refetch to get full row.
              refreshTasks()
              return prev
            }
            const next = [...prev]
            next[idx] = {
              ...next[idx],
              status: evt.status ?? next[idx].status,
              progress: evt.progress ?? next[idx].progress,
              result_key: evt.result_key ?? next[idx].result_key,
              error_message: evt.error ?? next[idx].error_message,
            }
            return next
          })
        }
      } catch {}
    }

    const ping = setInterval(() => {
      if (ws.readyState === WebSocket.OPEN) ws.send('ping')
    }, 30000)

    return () => {
      clearInterval(ping)
      ws.close()
    }
  }, [refreshTasks])

  const onTaskCreated = (task) => {
    setTasks((prev) => [task, ...prev])
  }

  const onCancel = async (id) => {
    try {
      const updated = await api.cancelTask(id)
      setTasks((prev) => prev.map((t) => (t.id === id ? updated : t)))
    } catch (e) {
      alert(e.message)
    }
  }

  return (
    <div className="dashboard">
      <aside>
        <UploadPanel onTaskCreated={onTaskCreated} />
        <div className="card status-card">
          <h3>Live updates</h3>
          <div className={`status-dot ${wsState}`} />
          <span className="muted">WebSocket: {wsState}</span>
        </div>
      </aside>
      <section>
        <div className="section-head">
          <h2>Your tasks</h2>
          <button className="ghost" onClick={refreshTasks}>Refresh</button>
        </div>
        <TaskList tasks={tasks} onCancel={onCancel} />
      </section>
    </div>
  )
}
