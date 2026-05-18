import { useState, useRef, useEffect, useCallback } from 'react'
import { useNavigate } from 'react-router-dom'
import ProgressBar from './ProgressBar'
import VideoPlayer from './VideoPlayer'
import {
  generateKlingPrompt,
  analyzeVideoStyle,
  startTextToVideo,
  getTextToVideoStatus,
  startOpenRouterVideo,
  getOpenRouterVideoStatus,
  fetchVideoModels,
} from '../utils/api'
import { getVideoProvider, getCredentials, VIDEO_PROVIDERS } from '../utils/credentials'

const ASPECT_RATIOS = ['16:9', '9:16', '1:1']
const ASPECT_RATIOS_OPENROUTER = ['16:9', '9:16']
const DURATIONS = ['5', '10']

function openRouterDurations(model = '') {
  const m = model.toLowerCase()
  if (m.includes('veo')) return ['4', '6', '8']
  if (m.includes('wan') || m.includes('kling')) return ['5', '10']
  return ['5', '8', '10']
}
const KLING_MODES   = [{ value: 'std', label: 'Standard' }, { value: 'pro', label: 'Pro' }]
const POLL_MS       = 3000

// Capture JPEG frame from video File at ~1 second
function captureVideoFrame(file) {
  return new Promise((resolve, reject) => {
    const url   = URL.createObjectURL(file)
    const video = document.createElement('video')
    video.muted   = true
    video.preload = 'metadata'
    video.onloadeddata = () => { video.currentTime = Math.min(1, video.duration * 0.1) }
    video.onseeked = () => {
      const canvas  = document.createElement('canvas')
      canvas.width  = Math.min(video.videoWidth, 640)
      canvas.height = Math.round(canvas.width * (video.videoHeight / video.videoWidth))
      canvas.getContext('2d').drawImage(video, 0, 0, canvas.width, canvas.height)
      URL.revokeObjectURL(url)
      resolve(canvas.toDataURL('image/jpeg', 0.8).split(',')[1])
    }
    video.onerror = () => { URL.revokeObjectURL(url); reject(new Error('Cannot read video')) }
    video.src = url
  })
}

export default function TextToVideo() {
  const navigate = useNavigate()

  // ── Provider state (read from credentials on mount) ──────────────────
  const [videoProvider, setVideoProvider] = useState(() => getVideoProvider())

  // Re-read when window gets focus (user may have saved settings)
  useEffect(() => {
    const refresh = () => {
      const provider = getVideoProvider()
      setVideoProvider(provider)
      if (provider === 'openrouter') {
        const opts = openRouterDurations(selectedModel)
        setDuration((d) => (opts.includes(d) ? d : opts[0]))
        setAspectRatio((a) => (ASPECT_RATIOS_OPENROUTER.includes(a) ? a : '16:9'))
      }
    }
    window.addEventListener('focus', refresh)
    refresh()
    return () => window.removeEventListener('focus', refresh)
  }, [])

  // ── OpenRouter model list ─────────────────────────────────────────────
  const [orModels, setOrModels]         = useState([])
  const [selectedModel, setSelectedModel] = useState('google/veo-3.1')

  useEffect(() => {
    fetchVideoModels()
      .then((models) => {
        setOrModels(models)
        if (models?.length) {
          setSelectedModel((current) =>
            models.some((m) => m.id === current) ? current : models[0].id,
          )
        }
      })
      .catch(() => {})
  }, [])

  useEffect(() => {
    if (videoProvider !== 'openrouter') return
    const opts = openRouterDurations(selectedModel)
    setDuration((d) => (opts.includes(d) ? d : opts[0]))
    if (selectedModel.toLowerCase().includes('veo')) {
      setAspectRatio((a) => (ASPECT_RATIOS_OPENROUTER.includes(a) ? a : '16:9'))
    }
  }, [selectedModel, videoProvider])

  // ── Idea & settings ───────────────────────────────────────────────────
  const [idea, setIdea]               = useState('')
  const [aspectRatio, setAspectRatio] = useState('16:9')
  const [duration, setDuration]       = useState('5')
  const [klingMode, setKlingMode]     = useState('std')

  // ── Reference video ───────────────────────────────────────────────────
  const [refVideo, setRefVideo]             = useState(null)
  const [refThumb, setRefThumb]             = useState(null)
  const [styleDesc, setStyleDesc]           = useState('')
  const [analyzingStyle, setAnalyzingStyle] = useState(false)
  const refVideoInput                       = useRef(null)

  // ── Prompt ────────────────────────────────────────────────────────────
  const [klingPrompt, setKlingPrompt]     = useState('')
  const [showPrompt, setShowPrompt]       = useState(false)
  const [showWatermark, setShowWatermark] = useState(true)

  // ── Task ──────────────────────────────────────────────────────────────
  const [phase, setPhase]         = useState('idle')
  const [progress, setProgress]   = useState(0)
  const [status, setStatus]       = useState('pending')
  const [outputUrl, setOutputUrl] = useState(null)
  const [error, setError]         = useState(null)

  const pollRef    = useRef(null)
  const stopPolling = useCallback(() => {
    if (pollRef.current) { clearInterval(pollRef.current); pollRef.current = null }
  }, [])
  useEffect(() => () => stopPolling(), [stopPolling])

  // ── Reference video handlers ──────────────────────────────────────────
  const handleRefVideoChange = async (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    e.target.value = ''
    setRefVideo(file)
    setRefThumb(URL.createObjectURL(file))
    setStyleDesc('')
    setAnalyzingStyle(true)
    try {
      const frame = await captureVideoFrame(file)
      const desc  = await analyzeVideoStyle(frame)
      setStyleDesc(desc)
    } catch { setStyleDesc('') }
    finally { setAnalyzingStyle(false) }
  }

  const removeRefVideo = () => {
    if (refThumb) URL.revokeObjectURL(refThumb)
    setRefVideo(null); setRefThumb(null); setStyleDesc('')
  }

  // ── Generate prompt (for Kling/mock modes) ────────────────────────────
  const handleGeneratePrompt = async () => {
    if (!idea.trim()) return
    setPhase('generating-prompt')
    setError(null)
    try {
      const prompt = await generateKlingPrompt(idea.trim(), styleDesc)
      setKlingPrompt(prompt)
      setShowPrompt(true)
      setPhase('prompt-ready')
    } catch (err) {
      setError(err.message)
      setPhase('idle')
    }
  }

  // ── Generate via OpenRouter Video API ────────────────────────────────
  const handleOpenRouterGenerate = async () => {
    const promptText = klingPrompt.trim() || idea.trim()
    if (!promptText) return

    setPhase('generating-video')
    setProgress(5)
    setStatus('processing')
    setError(null)
    setOutputUrl(null)

    try {
      const result = await startOpenRouterVideo({
        prompt:       promptText,
        model:        selectedModel,
        duration:     parseInt(duration),
        aspect_ratio: aspectRatio,
      })

      const genId = result.generation_id
      setProgress(10)

      pollRef.current = setInterval(async () => {
        try {
          const info = await getOpenRouterVideoStatus(genId)
          setProgress(info.progress ?? 50)
          setStatus(info.status)

          if (info.status === 'completed') {
            stopPolling()
            setOutputUrl(info.video_url)
            setPhase('done')
          } else if (info.status === 'failed') {
            stopPolling()
            setError(info.error || 'Video generation failed')
            setPhase('error')
          }
        } catch (err) {
          stopPolling(); setError(err.message); setPhase('error')
        }
      }, POLL_MS)

    } catch (err) {
      setError(err.message)
      setPhase(klingPrompt ? 'prompt-ready' : 'idle')
    }
  }

  // ── Generate via Kling direct ─────────────────────────────────────────
  const handleKlingGenerate = async () => {
    if (!klingPrompt.trim()) return
    setPhase('generating-video')
    setProgress(5)
    setStatus('pending')
    setError(null)
    setOutputUrl(null)

    try {
      const result = await startTextToVideo({
        kling_prompt:  klingPrompt,
        original_idea: idea,
        aspect_ratio:  aspectRatio,
        duration,
        mode:          klingMode,
      })

      setStatus('processing')
      setProgress(10)

      pollRef.current = setInterval(async () => {
        try {
          const info = await getTextToVideoStatus(result.task_id)
          setProgress(info.progress ?? 50)
          setStatus(info.status)
          if (info.status === 'completed') {
            stopPolling(); setOutputUrl(info.output_url); setPhase('done')
          } else if (info.status === 'failed') {
            stopPolling(); setError(info.error_message || 'Generation failed'); setPhase('error')
          }
        } catch (err) {
          stopPolling(); setError(err.message); setPhase('error')
        }
      }, POLL_MS)

    } catch (err) {
      setError(err.message)
      setPhase(klingPrompt ? 'prompt-ready' : 'idle')
    }
  }

  const handleReset = () => {
    stopPolling()
    setIdea(''); setKlingPrompt(''); setShowPrompt(false)
    removeRefVideo()
    setPhase('idle'); setProgress(0); setStatus('pending')
    setOutputUrl(null); setError(null)
  }

  const isOpenRouter       = videoProvider === 'openrouter'
  const aspectOptions      = isOpenRouter ? ASPECT_RATIOS_OPENROUTER : ASPECT_RATIOS
  const durationOptions    = isOpenRouter ? openRouterDurations(selectedModel) : DURATIONS
  const hasOpenRouterKey   = Boolean(getCredentials().openrouter?.trim())
  const wrongProviderHint  = hasOpenRouterKey && !isOpenRouter
  const isGeneratingPrompt = phase === 'generating-prompt'
  const isGeneratingVideo  = phase === 'generating-video'
  const isBusy             = isGeneratingPrompt || isGeneratingVideo

  // Provider display info
  const providerInfo = VIDEO_PROVIDERS.find((p) => p.value === videoProvider)

  return (
    <div className="space-y-5">
      {/* Section header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-xl bg-brand-600/20 flex items-center justify-center text-lg">🎥</div>
          <div>
            <h2 className="font-bold text-base">Text to Video</h2>
            <p className="text-xs text-white/40">อธิบายไอเดีย → AI สร้างวิดีโอ</p>
          </div>
        </div>
        {/* Provider badge */}
        <span className={`badge text-[10px] font-semibold ${
          videoProvider === 'mock'       ? 'bg-amber-500/15 text-amber-400' :
          videoProvider === 'openrouter' ? 'bg-emerald-500/15 text-emerald-400' :
          videoProvider === 'kling'      ? 'bg-blue-500/15 text-blue-400' :
                                           'bg-violet-500/15 text-violet-400'
        }`}>
          {providerInfo?.label || videoProvider}
        </span>
      </div>

      {wrongProviderHint && (
        <div className="card border-amber-500/30 bg-amber-500/8 space-y-2">
          <p className="text-sm font-semibold text-amber-400">
            มี OpenRouter API Key แล้ว แต่ Provider ยังไม่ใช่ OpenRouter
          </p>
          <p className="text-xs text-white/55 leading-relaxed">
            กด Settings → เลือก OpenRouter Video → บันทึก → กดปุ่มเขียว สร้างวิดีโอเลย
          </p>
        </div>
      )}

      {/* ── Step 1: Idea + settings ────────────────────────────────────── */}
      <div className="card space-y-4">
        <div>
          <label className="label">ไอเดียของคุณ</label>
          <textarea
            className="input min-h-[100px] resize-none"
            placeholder="เช่น: นักรบซามูไรเดินผ่านป่าไผ่ตอนรุ่งเช้า หมอกลอยขึ้น ภาพซีนีมาติก…"
            value={idea}
            onChange={(e) => setIdea(e.target.value)}
            disabled={isBusy || phase === 'done'}
            maxLength={2000}
          />
          <div className="text-right text-[11px] text-white/25 mt-1">{idea.length}/2000</div>
        </div>

        {/* Settings row */}
        <div className="grid grid-cols-3 gap-2">
          <div>
            <label className="label">Aspect</label>
            <select className="input text-sm py-2" value={aspectRatio}
              onChange={(e) => setAspectRatio(e.target.value)} disabled={isBusy}>
              {aspectOptions.map((r) => <option key={r}>{r}</option>)}
            </select>
          </div>
          <div>
            <label className="label">Duration</label>
            <select className="input text-sm py-2" value={duration}
              onChange={(e) => setDuration(e.target.value)} disabled={isBusy}>
              {durationOptions.map((d) => <option key={d} value={d}>{d}s</option>)}
            </select>
          </div>
          <div>
            <label className="label">
              {isOpenRouter ? 'Model' : 'Quality'}
            </label>
            {isOpenRouter ? (
              <select className="input text-sm py-2" value={selectedModel}
                onChange={(e) => setSelectedModel(e.target.value)} disabled={isBusy}>
                {(orModels.length ? orModels : [{ id: 'google/veo-3.1', label: 'Google Veo 3.1' }])
                  .map((m) => <option key={m.id} value={m.id}>{m.label}</option>)}
              </select>
            ) : (
              <select className="input text-sm py-2" value={klingMode}
                onChange={(e) => setKlingMode(e.target.value)} disabled={isBusy}>
                {KLING_MODES.map((m) => <option key={m.value} value={m.value}>{m.label}</option>)}
              </select>
            )}
          </div>
        </div>
      </div>

      {/* ── Reference video ────────────────────────────────────────────── */}
      <div className="card space-y-3">
        <div className="flex items-center justify-between">
          <div>
            <p className="text-sm font-semibold">วิดีโอที่ต้องการเรียนแบบ</p>
            <p className="text-xs text-white/40 mt-0.5">AI จะวิเคราะห์ style โดยอัตโนมัติ</p>
          </div>
          <span className="badge bg-white/8 text-white/35 border border-white/10">ไม่บังคับ</span>
        </div>

        {!refVideo ? (
          <div className={`drop-zone ${isBusy ? 'pointer-events-none opacity-50' : ''}`}
            onClick={() => refVideoInput.current?.click()}>
            <span className="text-3xl">🎞️</span>
            <p className="text-sm text-white/60 font-medium">แตะเพื่ออัปโหลดวิดีโออ้างอิง</p>
            <p className="text-xs text-white/30">MP4, MOV, AVI</p>
          </div>
        ) : (
          <div className="space-y-3">
            <div className="flex gap-3 items-start bg-surface-900/50 rounded-xl p-3">
              <div className="w-24 h-16 rounded-lg overflow-hidden bg-black shrink-0">
                <video src={refThumb} className="w-full h-full object-cover" muted playsInline />
              </div>
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium truncate">{refVideo.name}</p>
                <p className="text-xs text-white/40">{(refVideo.size / 1024 / 1024).toFixed(1)} MB</p>
                {analyzingStyle
                  ? <div className="flex items-center gap-2 mt-1.5"><div className="w-3 h-3 border border-brand-400 border-t-transparent rounded-full animate-spin" /><span className="text-xs text-brand-400">วิเคราะห์ style…</span></div>
                  : styleDesc ? <span className="text-xs text-emerald-400 mt-1.5 inline-block">✓ วิเคราะห์แล้ว</span>
                  : null}
              </div>
              {!isBusy && (
                <button onClick={removeRefVideo} className="text-white/25 hover:text-red-400 transition-colors shrink-0">
                  <svg className="w-4 h-4" fill="none" stroke="currentColor" strokeWidth={2} viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" d="M6 18 18 6M6 6l12 12" />
                  </svg>
                </button>
              )}
            </div>
            <div>
              <label className="label">Style ที่วิเคราะห์ได้ <span className="normal-case font-normal text-white/30">(แก้ไขได้)</span></label>
              <textarea className="input text-xs min-h-[60px] resize-none"
                placeholder="เช่น: ภาพ cinematic โทนสีส้มทอง แสงนุ่ม กล้องเคลื่อนช้า…"
                value={styleDesc} onChange={(e) => setStyleDesc(e.target.value)}
                disabled={analyzingStyle || isBusy} />
            </div>
            <button
              className="w-full flex items-center justify-center gap-2 py-2.5 rounded-xl border border-violet-500/30 bg-violet-500/8 text-violet-300 text-sm font-medium hover:bg-violet-500/15 transition-colors"
              onClick={() => navigate('/face-swap', { state: { sourceVideo: refVideo } })}
              disabled={isBusy}>
              <span>🎭</span> ใส่หน้าของฉันในวิดีโอนี้
              <svg className="w-4 h-4 opacity-60" fill="none" stroke="currentColor" strokeWidth={2} viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" d="M13.5 4.5 21 12m0 0-7.5 7.5M21 12H3" />
              </svg>
            </button>
          </div>
        )}
        <input ref={refVideoInput} type="file" accept="video/mp4,video/quicktime,video/avi,video/webm"
          className="hidden" onChange={handleRefVideoChange} />
      </div>

      {/* ── Primary action button ─────────────────────────────────────── */}
      {isOpenRouter ? (
        /* OpenRouter: ปุ่มหลักคือสร้างวิดีโอเลย */
        <div className="space-y-2">
          <button
            className="btn-primary w-full py-4 text-base bg-emerald-600 hover:bg-emerald-500"
            onClick={handleOpenRouterGenerate}
            disabled={!idea.trim() || isBusy || phase === 'done' || analyzingStyle}
          >
            {isGeneratingVideo ? (
              <><span className="w-5 h-5 border-2 border-white/40 border-t-white rounded-full animate-spin" /> กำลังสร้างวิดีโอ…</>
            ) : (
              <><span className="text-lg">⚡</span> สร้างวิดีโอเลย</>
            )}
          </button>

          {/* ปุ่มรอง: ปรับปรุง prompt ก่อน (ไม่บังคับ) */}
          <button
            className="w-full py-2 text-xs text-white/35 hover:text-white/60 transition-colors"
            onClick={handleGeneratePrompt}
            disabled={!idea.trim() || isBusy || phase === 'done' || analyzingStyle}
          >
            {isGeneratingPrompt
              ? '✨ กำลังปรับปรุง prompt…'
              : '✨ ปรับปรุง prompt ก่อน (ไม่บังคับ)'}
          </button>
        </div>
      ) : (
        /* Kling / Mock: ต้องสร้าง prompt ก่อน */
        <button
          className="btn-primary w-full"
          onClick={handleGeneratePrompt}
          disabled={!idea.trim() || isBusy || phase === 'done' || analyzingStyle}
        >
          {isGeneratingPrompt ? (
            <><span className="w-4 h-4 border-2 border-white/40 border-t-white rounded-full animate-spin" /> กำลังสร้าง prompt…</>
          ) : (
            <><span>✨</span> สร้าง Cinematic Prompt {styleDesc ? '(+ style)' : '→ แล้วสร้างวิดีโอ'}</>
          )}
        </button>
      )}

      {/* ── Prompt preview ─────────────────────────────────────────────── */}
      {showPrompt && (
        <div className="card space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-brand-400 uppercase tracking-wider">
              {isOpenRouter ? 'Video Prompt (OpenRouter)' : 'Kling AI Prompt'}
            </span>
            <button className="text-xs text-white/40 hover:text-white/70" onClick={() => setShowPrompt(false)}>ซ่อน</button>
          </div>
          <textarea className="input text-sm min-h-[90px] resize-none"
            value={klingPrompt} onChange={(e) => setKlingPrompt(e.target.value)}
            disabled={isBusy || phase === 'done'} />
          <p className="text-[11px] text-white/30">แก้ไข prompt ได้ก่อนกดสร้าง</p>

          {/* Generate button depends on provider */}
          {isOpenRouter ? (
            <button className="btn-primary w-full bg-emerald-600 hover:bg-emerald-500"
              onClick={handleOpenRouterGenerate}
              disabled={!klingPrompt.trim() || isBusy || phase === 'done'}>
              {isGeneratingVideo
                ? <><span className="w-4 h-4 border-2 border-white/40 border-t-white rounded-full animate-spin" /> กำลังสร้างวิดีโอ…</>
                : <><span>⚡</span> สร้างวิดีโอ (OpenRouter)</>}
            </button>
          ) : (
            <button className="btn-primary w-full"
              onClick={handleKlingGenerate}
              disabled={!klingPrompt.trim() || isBusy || phase === 'done'}>
              {isGeneratingVideo
                ? <><span className="w-4 h-4 border-2 border-white/40 border-t-white rounded-full animate-spin" /> กำลังสร้างวิดีโอ…</>
                : <><span>🚀</span> Generate Video</>}
            </button>
          )}
        </div>
      )}

      {/* Progress */}
      {phase === 'generating-video' && (
        <div className="card"><ProgressBar progress={progress} status={status} /></div>
      )}

      {/* Error */}
      {phase === 'error' && error && (
        <div className="card border-red-500/20 bg-red-500/5 space-y-3">
          <div className="flex items-start gap-3">
            <span className="text-xl">⚠️</span>
            <div>
              <p className="text-sm font-medium text-red-400">สร้างวิดีโอไม่สำเร็จ</p>
              <p className="text-xs text-white/50 mt-1 whitespace-pre-line">{error}</p>
            </div>
          </div>
          <button className="btn-secondary w-full text-sm" onClick={handleReset}>ลองใหม่</button>
        </div>
      )}

      {/* Result */}
      {phase === 'done' && outputUrl && (
        <div className="card space-y-4">
          <div className="flex items-center justify-between">
            <span className="text-sm font-semibold text-emerald-400">วิดีโอพร้อมแล้ว</span>
            <button className="btn-secondary text-xs py-1.5 px-3" onClick={handleReset}>สร้างใหม่</button>
          </div>
          <VideoPlayer url={outputUrl} showWatermark={showWatermark} onWatermarkChange={setShowWatermark} />
        </div>
      )}
    </div>
  )
}
