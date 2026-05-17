const K = {
  OPENROUTER:    'aivg_or_key',
  KLING_ID:      'aivg_kling_id',
  KLING_SEC:     'aivg_kling_sec',
  REPLICATE:     'aivg_replicate_key',
  VIDEO_PROVIDER: 'aivg_video_provider',  // mock | openrouter | kling | replicate
}

export const VIDEO_PROVIDERS = [
  { value: 'mock',        label: 'Mock (ทดสอบ ฟรี)',         needsOpenRouter: false, needsKling: false, needsReplicate: false },
  { value: 'openrouter',  label: 'OpenRouter Video',          needsOpenRouter: true,  needsKling: false, needsReplicate: false },
  { value: 'kling',       label: 'Kling Direct',              needsOpenRouter: false, needsKling: true,  needsReplicate: false },
  { value: 'replicate',   label: 'Replicate',                 needsOpenRouter: false, needsKling: false, needsReplicate: true  },
]

export function saveCredentials({ openrouter, klingId, klingSecret, replicate, videoProvider }) {
  if (openrouter    !== undefined) localStorage.setItem(K.OPENROUTER,     openrouter)
  if (klingId       !== undefined) localStorage.setItem(K.KLING_ID,       klingId)
  if (klingSecret   !== undefined) localStorage.setItem(K.KLING_SEC,      klingSecret)
  if (replicate     !== undefined) localStorage.setItem(K.REPLICATE,      replicate)
  if (videoProvider !== undefined) localStorage.setItem(K.VIDEO_PROVIDER, videoProvider)
}

export function getCredentials() {
  return {
    openrouter:    localStorage.getItem(K.OPENROUTER)     || '',
    klingId:       localStorage.getItem(K.KLING_ID)       || '',
    klingSecret:   localStorage.getItem(K.KLING_SEC)      || '',
    replicate:     localStorage.getItem(K.REPLICATE)      || '',
    videoProvider: localStorage.getItem(K.VIDEO_PROVIDER) || 'mock',
  }
}

export function clearCredentials() {
  Object.values(K).forEach((k) => localStorage.removeItem(k))
}

export function hasCredentials() {
  const c = getCredentials()
  return !!(c.openrouter || (c.klingId && c.klingSecret) || c.replicate)
}

export function getVideoProvider() {
  return localStorage.getItem(K.VIDEO_PROVIDER) || 'mock'
}
