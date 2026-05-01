// Lightweight API client. No external HTTP libs — fetch is fine here.

const RAW_BASE = import.meta.env.VITE_API_BASE || 'http://localhost:8000'
export const API_BASE = RAW_BASE.replace(/\/$/, '')
export const API_PREFIX = '/api/v1'

const TOKEN_KEY = 'mpaas.access_token'
const REFRESH_KEY = 'mpaas.refresh_token'

export const tokenStore = {
  get access() {
    return sessionStorage.getItem(TOKEN_KEY)
  },
  get refresh() {
    return sessionStorage.getItem(REFRESH_KEY)
  },
  set(access, refresh) {
    sessionStorage.setItem(TOKEN_KEY, access)
    if (refresh) sessionStorage.setItem(REFRESH_KEY, refresh)
  },
  clear() {
    sessionStorage.removeItem(TOKEN_KEY)
    sessionStorage.removeItem(REFRESH_KEY)
  },
}

async function request(path, { method = 'GET', body, formData, headers = {} } = {}) {
  const url = `${API_BASE}${API_PREFIX}${path}`
  const opts = { method, headers: { ...headers } }
  const token = tokenStore.access
  if (token) opts.headers['Authorization'] = `Bearer ${token}`
  if (formData) {
    opts.body = formData
  } else if (body !== undefined) {
    opts.headers['Content-Type'] = 'application/json'
    opts.body = JSON.stringify(body)
  }
  const res = await fetch(url, opts)
  const text = await res.text()
  const data = text ? safeJson(text) : null
  if (!res.ok) {
    const detail = (data && data.detail) || res.statusText
    throw new Error(typeof detail === 'string' ? detail : JSON.stringify(detail))
  }
  return data
}

function safeJson(text) {
  try {
    return JSON.parse(text)
  } catch {
    return text
  }
}

export const api = {
  // ---- auth ----
  async register({ email, password, full_name }) {
    return request('/auth/register', { method: 'POST', body: { email, password, full_name } })
  },
  async login({ email, password }) {
    const fd = new URLSearchParams()
    fd.set('username', email)
    fd.set('password', password)
    const res = await fetch(`${API_BASE}${API_PREFIX}/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      body: fd,
    })
    if (!res.ok) {
      const txt = await res.text()
      throw new Error(safeJson(txt)?.detail || 'Login failed')
    }
    return res.json()
  },
  me() {
    return request('/auth/me')
  },

  // ---- uploads ----
  async upload(file, onProgress) {
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest()
      xhr.open('POST', `${API_BASE}${API_PREFIX}/uploads`)
      const token = tokenStore.access
      if (token) xhr.setRequestHeader('Authorization', `Bearer ${token}`)
      xhr.upload.onprogress = (e) => {
        if (e.lengthComputable && onProgress) {
          onProgress(Math.round((e.loaded / e.total) * 100))
        }
      }
      xhr.onload = () => {
        if (xhr.status >= 200 && xhr.status < 300) {
          resolve(JSON.parse(xhr.responseText))
        } else {
          let msg = xhr.statusText
          try { msg = JSON.parse(xhr.responseText).detail || msg } catch {}
          reject(new Error(msg))
        }
      }
      xhr.onerror = () => reject(new Error('Network error'))
      const fd = new FormData()
      fd.append('file', file)
      xhr.send(fd)
    })
  },

  // ---- tasks ----
  createTask(payload) {
    return request('/tasks', { method: 'POST', body: payload })
  },
  listTasks() {
    return request('/tasks?limit=100')
  },
  getTask(id) {
    return request(`/tasks/${id}`)
  },
  cancelTask(id) {
    return request(`/tasks/${id}/cancel`, { method: 'POST' })
  },
  downloadUrl(id) {
    return request(`/tasks/${id}/download`)
  },
}

export function openTaskWebSocket(token) {
  const proto = API_BASE.startsWith('https') ? 'wss' : 'ws'
  const host = API_BASE.replace(/^https?:\/\//, '')
  return new WebSocket(`${proto}://${host}${API_PREFIX}/ws/tasks?token=${encodeURIComponent(token)}`)
}
