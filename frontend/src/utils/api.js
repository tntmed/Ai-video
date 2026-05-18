import axios from 'axios'
import { getCredentials } from './credentials'
import { getToken, clearSession } from './auth'

const api = axios.create({
  baseURL: '/api',
  timeout: 60_000,
})

// Attach auth + API credential headers automatically
api.interceptors.request.use((config) => {
  const token = getToken()
  if (token) config.headers.Authorization = `Bearer ${token}`

  const { openrouter, klingId, klingSecret, replicate } = getCredentials()
  if (openrouter)  config.headers['X-OpenRouter-Key']   = openrouter
  if (klingId)     config.headers['X-Kling-Key-Id']     = klingId
  if (klingSecret) config.headers['X-Kling-Key-Secret'] = klingSecret
  if (replicate)   config.headers['X-Replicate-Key']    = replicate
  return config
})

api.interceptors.response.use(
  (r) => r,
  (err) => {
    if (err.response?.status === 401 && !err.config?.url?.includes('/auth/login')) {
      clearSession()
      if (window.location.pathname !== '/login') {
        window.location.href = '/login'
      }
    }
    const detail = err.response?.data?.detail
    const msg =
      (typeof detail === 'string' ? detail : detail?.message) ||
      err.response?.data?.message ||
      err.message ||
      'An unexpected error occurred'
    return Promise.reject(new Error(msg))
  }
)

// ── Prompt helpers ─────────────────────────────────────────────────────────

export async function generateKlingPrompt(idea, styleDescription = '') {
  const { data } = await api.post('/text-to-video/generate-prompt', {
    idea,
    style_description: styleDescription,
  })
  return data.kling_prompt
}

export async function analyzeVideoStyle(frameBase64) {
  const { data } = await api.post('/text-to-video/analyze-style', {
    frame_base64: frameBase64,
  })
  return data.style_description
}

// ── OpenRouter Video ───────────────────────────────────────────────────────

export async function fetchVideoModels() {
  const { data } = await api.get('/text-to-video/openrouter/models')
  return data.models  // [{ id, label }]
}

export async function startOpenRouterVideo({ prompt, model, duration, aspect_ratio }) {
  const { data } = await api.post('/text-to-video/openrouter', {
    prompt,
    model,
    duration,
    aspect_ratio,
  })
  return data  // { generation_id, status }
}

export async function getOpenRouterVideoStatus(generationId) {
  const { data } = await api.get(`/text-to-video/openrouter/status/${generationId}`)
  return data  // { generation_id, status, progress, video_url, error }
}

// ── Kling direct ───────────────────────────────────────────────────────────

export async function startTextToVideo({ kling_prompt, original_idea, aspect_ratio, duration, mode }) {
  const { data } = await api.post('/text-to-video/start', {
    kling_prompt, original_idea, aspect_ratio, duration, mode,
  })
  return data
}

export async function getTextToVideoStatus(taskId) {
  const { data } = await api.get(`/text-to-video/status/${taskId}`)
  return data
}

// ── Face swap ──────────────────────────────────────────────────────────────

export async function startFaceSwap({ sourceVideo, faceImages, consentGiven }) {
  const form = new FormData()
  form.append('source_video', sourceVideo)
  faceImages.forEach((img) => form.append('face_images', img))
  form.append('consent_given', consentGiven ? 'true' : 'false')

  const { data } = await api.post('/face-swap/start', form, {
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 120_000,
  })
  return data
}

export async function getFaceSwapStatus(taskId) {
  const { data } = await api.get(`/face-swap/status/${taskId}`)
  return data
}

// ── History ────────────────────────────────────────────────────────────────

export async function getHistory(skip = 0, limit = 50) {
  const { data } = await api.get('/history', { params: { skip, limit } })
  return data
}

export async function deleteHistoryItem(taskId) {
  await api.delete(`/history/${taskId}`)
}
