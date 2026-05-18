const TOKEN_KEY = 'aivg_auth_token'
const USER_KEY = 'aivg_auth_user'

export function getToken() {
  return localStorage.getItem(TOKEN_KEY) || ''
}

export function getUsername() {
  return localStorage.getItem(USER_KEY) || ''
}

export function saveSession({ access_token, username }) {
  localStorage.setItem(TOKEN_KEY, access_token)
  localStorage.setItem(USER_KEY, username)
}

export function clearSession() {
  localStorage.removeItem(TOKEN_KEY)
  localStorage.removeItem(USER_KEY)
}

export function isAuthenticated() {
  return !!getToken()
}

export async function login(username, password) {
  const res = await fetch('/api/auth/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password }),
  })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) {
    throw new Error(data.detail || 'Login failed')
  }
  saveSession(data)
  return data
}

export async function validateSession() {
  const token = getToken()
  if (!token) return false
  try {
    const res = await fetch('/api/auth/me', {
      headers: { Authorization: `Bearer ${token}` },
    })
    if (res.status === 401) {
      clearSession()
      return false
    }
    if (!res.ok) {
      return true
    }
    const data = await res.json()
    if (data.username) localStorage.setItem(USER_KEY, data.username)
    return true
  } catch {
    // เครือข่าย/API ล่ม — อย่าลบ session ทันที
    return true
  }
}

export function logout() {
  clearSession()
}
