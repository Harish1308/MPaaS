import { api } from '../api.js'

const STATUS_COLOR = {
  pending: 'pending', queued: 'queued', running: 'running',
  success: 'success', failed: 'failed', cancelled: 'cancelled',
}

function fmtDate(s) {
  if (!s) return '—'
  return new Date(s).toLocaleString()
}

export default function TaskCard({ task, onCancel }) {
  const downloadable = task.status === 'success' && task.result_key
  const cancellable = ['pending', 'queued', 'running'].includes(task.status)

  const onDownload = async () => {
    try {
      const r = await api.downloadUrl(task.id)
      window.open(r.url, '_blank', 'noopener')
    } catch (e) {
      alert(e.message)
    }
  }

  return (
    <article className="card task-card">
      <header>
        <div>
          <strong>{task.source_filename}</strong>
          <div className="muted small">
            {task.kind} · {(task.source_size_bytes / 1024).toFixed(1)} KB
          </div>
        </div>
        <span className={`badge badge-${STATUS_COLOR[task.status] || 'pending'}`}>
          {task.status}
        </span>
      </header>

      <div className="bar small">
        <div className="bar-fill" style={{ width: `${task.progress || 0}%` }} />
      </div>

      <dl className="meta">
        <div><dt>Priority</dt><dd>{task.priority}</dd></div>
        <div><dt>Created</dt><dd>{fmtDate(task.created_at)}</dd></div>
        <div><dt>Finished</dt><dd>{fmtDate(task.finished_at)}</dd></div>
      </dl>

      {task.error_message && (
        <div className="error small">{task.error_message}</div>
      )}

      <footer>
        {downloadable && (
          <button className="primary small" onClick={onDownload}>Download result</button>
        )}
        {cancellable && (
          <button className="ghost small" onClick={() => onCancel(task.id)}>Cancel</button>
        )}
      </footer>
    </article>
  )
}
