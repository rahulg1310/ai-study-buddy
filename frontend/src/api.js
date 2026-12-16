import axios from 'axios'

/*
  One shared axios instance for the whole app.

  - The backend URL comes from VITE_API_URL in frontend/.env
  - The login token is attached to every request automatically
  - If the backend says 401 (token expired/invalid) we log the user out

  Usage:   const res = await api.get('/documents')
*/

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000',
})

export function getToken() {
  const raw = localStorage.getItem('token')
  if (!raw) return null
  // older versions saved the token with JSON.stringify (with quotes) — handle both
  return raw.startsWith('"') ? raw.slice(1, -1) : raw
}

export function saveSession(token, user) {
  localStorage.setItem('token', token)
  localStorage.setItem('user', JSON.stringify(user))
}

export function clearSession() {
  localStorage.removeItem('token')
  localStorage.removeItem('user')
}

export function getStoredUser() {
  try {
    return JSON.parse(localStorage.getItem('user'))
  } catch {
    return null
  }
}

api.interceptors.request.use((config) => {
  const token = getToken()
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401 && getToken()) {
      clearSession()
      window.location.href = '/signin'
    }
    return Promise.reject(error)
  },
)

// Turns any axios error into a sentence we can show to the user
export function errorMessage(error, fallback = 'Something went wrong. Please try again.') {
  if (!error.response) return 'Cannot reach the server. Is the backend running?'
  const detail = error.response.data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail) && detail[0]?.msg) return detail[0].msg.replace('Value error, ', '')
  return fallback
}

// Today's date in the user's own time zone, as YYYY-MM-DD
export function localToday() {
  const now = new Date()
  const offset = now.getTimezoneOffset() * 60000
  return new Date(now.getTime() - offset).toISOString().slice(0, 10)
}

export default api
