import { useRef, useState } from 'react'
import { api } from '../api.js'

const KIND_OPTIONS = [
  { value: 'resize', label: 'Resize' },
  { value: 'thumbnail', label: 'Thumbnail' },
  { value: 'convert', label: 'Convert format' },
]
const PRIORITY_OPTIONS = [
  { value: 'high_priority', label: 'High priority' },
  { value: 'bulk', label: 'Bulk' },
]
const FORMAT_OPTIONS = ['JPEG', 'PNG', 'WEBP']

export default function UploadPanel({ onTaskCreated }) {
  const [file, setFile] = useState(null)
  const [progress, setProgress] = useState(0)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const [kind, setKind] = useState('resize')
  const [priority, setPriority] = useState('high_priority')
  const [width, setWidth] = useState(800)
  const [height, setHeight] = useState(600)
  const [size, setSize] = useState(256)
  const [format, setFormat] = useState('WEBP')
  const inputRef = useRef(null)

  const onPick = (f) => {
    if (!f) return
    if (!f.type.startsWith('image/')) {
      setErr('Only image files are supported.')
      return
    }
    setErr('')
    setFile(f)
    setProgress(0)
  }

  const onDrop = (e) => {
    e.preventDefault()
    const f = e.dataTransfer.files?.[0]
    onPick(f)
  }

  const submit = async (e) => {
    e.preventDefault()
    if (!file) {
      setErr('Pick an image first.')
      return
    }
    setBusy(true)
    setErr('')
    try {
      const upload = await api.upload(file, setProgress)
      const params =
        kind === 'thumbnail'
          ? { size: Number(size), format }
          : kind === 'resize'
          ? { width: Number(width), height: Number(height), format }
          : { format }
      const task = await api.createTask({
        kind,
        priority,
        source_key: upload.object_key,
        source_filename: upload.filename,
        source_size_bytes: upload.size_bytes,
        params,
      })
      onTaskCreated(task)
      setFile(null)
      setProgress(0)
      if (inputRef.current) inputRef.current.value = ''
    } catch (ex) {
      setErr(ex.message || 'Upload failed')
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="card upload-card" onSubmit={submit}>
      <h3>New processing task</h3>

      <div
        className={`dropzone ${file ? 'has-file' : ''}`}
        onClick={() => inputRef.current?.click()}
        onDragOver={(e) => e.preventDefault()}
        onDrop={onDrop}
      >
        <input
          ref={inputRef}
          type="file"
          accept="image/*"
          onChange={(e) => onPick(e.target.files?.[0])}
          hidden
        />
        {file ? (
          <>
            <strong>{file.name}</strong>
            <span className="muted">{(file.size / 1024).toFixed(1)} KB</span>
          </>
        ) : (
          <>
            <span>Drop an image or click to browse</span>
            <span className="muted">JPEG / PNG / WebP</span>
          </>
        )}
      </div>

      <label>
        Operation
        <select value={kind} onChange={(e) => setKind(e.target.value)}>
          {KIND_OPTIONS.map((k) => (
            <option key={k.value} value={k.value}>{k.label}</option>
          ))}
        </select>
      </label>

      {kind === 'resize' && (
        <div className="row">
          <label>
            Width
            <input type="number" min={1} value={width} onChange={(e) => setWidth(e.target.value)} />
          </label>
          <label>
            Height
            <input type="number" min={1} value={height} onChange={(e) => setHeight(e.target.value)} />
          </label>
        </div>
      )}
      {kind === 'thumbnail' && (
        <label>
          Edge size
          <input type="number" min={16} value={size} onChange={(e) => setSize(e.target.value)} />
        </label>
      )}

      <label>
        Output format
        <select value={format} onChange={(e) => setFormat(e.target.value)}>
          {FORMAT_OPTIONS.map((f) => <option key={f} value={f}>{f}</option>)}
        </select>
      </label>

      <label>
        Priority queue
        <select value={priority} onChange={(e) => setPriority(e.target.value)}>
          {PRIORITY_OPTIONS.map((p) => (
            <option key={p.value} value={p.value}>{p.label}</option>
          ))}
        </select>
      </label>

      {progress > 0 && progress < 100 && (
        <div className="bar"><div className="bar-fill" style={{ width: `${progress}%` }} /></div>
      )}
      {err && <div className="error">{err}</div>}

      <button className="primary" disabled={busy}>
        {busy ? 'Submitting…' : 'Process'}
      </button>
    </form>
  )
}
