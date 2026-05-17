import { useState, useRef, useCallback, useEffect } from 'react'
import { useLocation } from 'react-router-dom'
import ProgressBar from './ProgressBar'
import VideoPlayer from './VideoPlayer'
import { startFaceSwap, getFaceSwapStatus } from '../utils/api'

const POLL_INTERVAL_MS = 3000

const CONSENTS = [
  {
    id: 'own',
    text: 'I own the source video or have written consent from the person(s) in it.',
  },
  {
    id: 'face',
    text: 'I own or have explicit consent from the owner of every face photo uploaded.',
  },
  {
    id: 'purpose',
    text: 'I will NOT use this output for impersonation, fraud, political manipulation, or non-consensual distribution.',
  },
  {
    id: 'disclose',
    text: 'I understand this content is AI-generated and will disclose that fact when sharing.',
  },
]

export default function FaceSwapVideo() {
  const location = useLocation()

  const [consented, setConsented]         = useState({})
  // Pre-fill source video if navigated from Text-to-Video reference shortcut
  const [sourceVideo, setSourceVideo]     = useState(location.state?.sourceVideo ?? null)
  const [faceImages, setFaceImages]       = useState([])
  const [showWatermark, setShowWatermark] = useState(true)

  const [phase, setPhase]         = useState('idle')
  const [progress, setProgress]   = useState(0)
  const [status, setStatus]       = useState('pending')
  const [outputUrl, setOutputUrl] = useState(null)
  const [error, setError]         = useState(null)
  const [isMockResult, setIsMockResult] = useState(false)

  const videoInputRef = useRef(null)
  const faceInputRef  = useRef(null)
  const pollRef       = useRef(null)

  const stopPolling = useCallback(() => {
    if (pollRef.current) { clearInterval(pollRef.current); pollRef.current = null }
  }, [])

  useEffect(() => () => stopPolling(), [stopPolling])

  const allConsented = CONSENTS.every((c) => consented[c.id])

  const handleVideoChange = (e) => {
    const file = e.target.files?.[0]
    if (file) setSourceVideo(file)
  }

  const handleFaceChange = (e) => {
    const files = Array.from(e.target.files || [])
    setFaceImages((prev) => {
      const merged = [...prev, ...files].slice(0, 3)
      return merged
    })
    e.target.value = ''
  }

  const removeFaceImage = (idx) => {
    setFaceImages((prev) => prev.filter((_, i) => i !== idx))
  }

  const handleStart = async () => {
    if (!allConsented || !sourceVideo || faceImages.length === 0) return
    setPhase('uploading')
    setError(null)
    setProgress(5)
    setStatus('pending')
    setOutputUrl(null)

    try {
      const result = await startFaceSwap({
        sourceVideo,
        faceImages,
        consentGiven: true,
      })

      setPhase('processing')
      setProgress(10)
      setStatus('processing')

      pollRef.current = setInterval(async () => {
        try {
          const info = await getFaceSwapStatus(result.task_id)
          setProgress(info.progress ?? 50)
          setStatus(info.status)

          if (info.status === 'completed') {
            stopPolling()
            setOutputUrl(info.output_url)
            setIsMockResult(info.provider === 'mock')
            setPhase('done')
          } else if (info.status === 'failed') {
            stopPolling()
            setError(info.error_message || 'Face swap failed')
            setPhase('error')
          }
        } catch (err) {
          stopPolling()
          setError(err.message)
          setPhase('error')
        }
      }, POLL_INTERVAL_MS)

    } catch (err) {
      setError(err.message)
      setPhase('idle')
    }
  }

  const handleReset = () => {
    stopPolling()
    setSourceVideo(null)
    setFaceImages([])
    setPhase('idle')
    setProgress(0)
    setStatus('pending')
    setOutputUrl(null)
    setError(null)
  }

  const isBusy = phase === 'uploading' || phase === 'processing'

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex items-center gap-3">
        <div className="w-9 h-9 rounded-xl bg-violet-600/20 flex items-center justify-center text-lg">🎭</div>
        <div>
          <h2 className="font-bold text-base">Face Swap Video</h2>
          <p className="text-xs text-white/40">Replace faces in a video with AI</p>
        </div>
      </div>

      {/* Ethics banner */}
      <div className="card border-amber-500/20 bg-amber-500/5">
        <div className="flex gap-3">
          <span className="text-xl shrink-0">⚖️</span>
          <div>
            <p className="text-sm font-semibold text-amber-400">Ethical Use Required</p>
            <p className="text-xs text-white/50 mt-1 leading-relaxed">
              Face-swap technology must only be used with explicit consent from all individuals depicted.
              Impersonation, non-consensual deepfakes, and political manipulation are strictly prohibited.
            </p>
          </div>
        </div>
      </div>

      {/* Consent checkboxes */}
      <div className="card space-y-3">
        <p className="text-xs font-semibold text-white/60 uppercase tracking-wider">Consent Acknowledgement</p>
        {CONSENTS.map((c) => (
          <label key={c.id} className="flex items-start gap-3 cursor-pointer group">
            <div
              className={`mt-0.5 w-5 h-5 shrink-0 rounded-md border flex items-center justify-center transition-colors ${
                consented[c.id]
                  ? 'bg-brand-600 border-brand-600'
                  : 'border-white/20 group-hover:border-white/40'
              }`}
              onClick={() => setConsented((p) => ({ ...p, [c.id]: !p[c.id] }))}
            >
              {consented[c.id] && (
                <svg className="w-3 h-3 text-white" fill="none" stroke="currentColor" strokeWidth={2.5} viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" d="m4.5 12.75 6 6 9-13.5" />
                </svg>
              )}
            </div>
            <span className="text-xs text-white/70 leading-relaxed">{c.text}</span>
          </label>
        ))}

        {!allConsented && (
          <p className="text-[11px] text-amber-400/80 text-center pt-1">
            All items must be acknowledged to proceed.
          </p>
        )}
      </div>

      {/* File uploads */}
      {allConsented && (
        <>
          {/* Source video */}
          <div className="card space-y-3">
            <label className="label">Source Video</label>

            {sourceVideo ? (
              <div className="flex items-center gap-3 bg-surface-900 rounded-xl p-3">
                <span className="text-2xl">🎬</span>
                <div className="flex-1 min-w-0">
                  <p className="text-sm font-medium truncate">{sourceVideo.name}</p>
                  <p className="text-xs text-white/40">{(sourceVideo.size / 1024 / 1024).toFixed(1)} MB</p>
                </div>
                {!isBusy && (
                  <button
                    className="text-white/30 hover:text-red-400 transition-colors"
                    onClick={() => setSourceVideo(null)}
                  >
                    <svg className="w-5 h-5" fill="none" stroke="currentColor" strokeWidth={2} viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" d="M6 18 18 6M6 6l12 12" />
                    </svg>
                  </button>
                )}
              </div>
            ) : (
              <div className="drop-zone" onClick={() => videoInputRef.current?.click()}>
                <span className="text-3xl">📽️</span>
                <p className="text-sm text-white/60 font-medium">Tap to upload source video</p>
                <p className="text-xs text-white/30">MP4, MOV, AVI, WEBM — max 200 MB</p>
              </div>
            )}

            <input
              ref={videoInputRef}
              type="file"
              accept="video/mp4,video/quicktime,video/avi,video/webm"
              className="hidden"
              onChange={handleVideoChange}
            />
          </div>

          {/* Face images */}
          <div className="card space-y-3">
            <div className="flex items-center justify-between">
              <label className="label mb-0">Face Reference Photos ({faceImages.length}/3)</label>
              {faceImages.length < 3 && !isBusy && (
                <button
                  className="text-xs text-brand-400 hover:text-brand-300"
                  onClick={() => faceInputRef.current?.click()}
                >
                  + Add photo
                </button>
              )}
            </div>

            {faceImages.length === 0 ? (
              <div className="drop-zone" onClick={() => faceInputRef.current?.click()}>
                <span className="text-3xl">🤳</span>
                <p className="text-sm text-white/60 font-medium">Tap to upload face photos</p>
                <p className="text-xs text-white/30">JPG, PNG, WEBP — up to 3 photos, max 10 MB each</p>
              </div>
            ) : (
              <div className="grid grid-cols-3 gap-2">
                {faceImages.map((img, idx) => (
                  <div key={idx} className="relative aspect-square rounded-xl overflow-hidden bg-surface-900">
                    <img
                      src={URL.createObjectURL(img)}
                      alt={`Face ${idx + 1}`}
                      className="w-full h-full object-cover"
                    />
                    {!isBusy && (
                      <button
                        className="absolute top-1 right-1 w-5 h-5 rounded-full bg-black/60 flex items-center justify-center text-white/70 hover:text-red-400"
                        onClick={() => removeFaceImage(idx)}
                      >
                        <svg className="w-3 h-3" fill="none" stroke="currentColor" strokeWidth={2.5} viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" d="M6 18 18 6M6 6l12 12" />
                        </svg>
                      </button>
                    )}
                  </div>
                ))}

                {faceImages.length < 3 && !isBusy && (
                  <button
                    className="aspect-square rounded-xl border-2 border-dashed border-white/15 hover:border-brand-500/50 flex items-center justify-center text-white/30 hover:text-white/50 transition-colors"
                    onClick={() => faceInputRef.current?.click()}
                  >
                    <svg className="w-6 h-6" fill="none" stroke="currentColor" strokeWidth={1.5} viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" d="M12 4.5v15m7.5-7.5h-15" />
                    </svg>
                  </button>
                )}
              </div>
            )}

            <input
              ref={faceInputRef}
              type="file"
              accept="image/jpeg,image/png,image/webp"
              multiple
              className="hidden"
              onChange={handleFaceChange}
            />
          </div>

          {/* Start button */}
          <button
            className="btn-primary w-full"
            onClick={handleStart}
            disabled={isBusy || !sourceVideo || faceImages.length === 0}
          >
            {isBusy ? (
              <><span className="w-4 h-4 border-2 border-white/40 border-t-white rounded-full animate-spin" />
                {phase === 'uploading' ? 'Uploading…' : 'Processing…'}
              </>
            ) : (
              <><span>🎭</span> Start Face Swap</>
            )}
          </button>
        </>
      )}

      {/* Progress */}
      {(phase === 'uploading' || phase === 'processing') && (
        <div className="card">
          <ProgressBar progress={progress} status={status} />
        </div>
      )}

      {/* Error */}
      {phase === 'error' && error && (
        <div className="card border-red-500/20 bg-red-500/5 space-y-3">
          <div className="flex items-start gap-3">
            <span className="text-xl">⚠️</span>
            <div>
              <p className="text-sm font-medium text-red-400">Face Swap Failed</p>
              <p className="text-xs text-white/50 mt-1">{error}</p>
            </div>
          </div>
          <button className="btn-secondary w-full text-sm" onClick={handleReset}>Try Again</button>
        </div>
      )}

      {/* Result */}
      {phase === 'done' && outputUrl && (
        <div className="card space-y-4">
          <div className="flex items-center justify-between">
            <span className="text-sm font-semibold text-emerald-400">
              {isMockResult ? 'ผลลัพธ์ (Mock Mode)' : 'Face Swap Complete'}
            </span>
            <button className="btn-secondary text-xs py-1.5 px-3" onClick={handleReset}>New Swap</button>
          </div>

          {/* Mock mode warning — face was NOT actually swapped */}
          {isMockResult && (
            <div className="rounded-xl border border-orange-500/30 bg-orange-500/8 p-4 space-y-3">
              <div className="flex items-start gap-3">
                <span className="text-xl shrink-0">⚠️</span>
                <div>
                  <p className="text-sm font-semibold text-orange-400">MOCK MODE — ยังไม่ได้ swap จริง</p>
                  <p className="text-xs text-white/50 mt-1 leading-relaxed">
                    วิดีโอนี้ยังเป็นต้นฉบับ — หน้ายังไม่ได้เปลี่ยน
                  </p>
                </div>
              </div>

              <p className="text-xs font-semibold text-white/60">วิธีเปิดใช้งาน Face Swap จริง:</p>

              {/* Option A: Replicate */}
              <div className="bg-black/30 rounded-lg p-3 space-y-1.5">
                <p className="text-[11px] text-emerald-400 font-semibold">✅ วิธีที่ 1 — Replicate API (แนะนำ, ไม่ต้อง compile)</p>
                <p className="text-[11px] text-white/40">1. สมัครฟรีที่ replicate.com</p>
                <p className="text-[11px] text-white/40">2. กดไอคอน ⚙️ ด้านบน → ใส่ Replicate API Token</p>
                <p className="text-[11px] text-white/40">3. ใน backend/.env ตั้ง:</p>
                <div className="font-mono text-[11px] text-emerald-300 pl-3">
                  <p>FACE_SWAP_PROVIDER=replicate</p>
                  <p>REPLICATE_API_KEY=r8_xxx...</p>
                </div>
              </div>

              {/* Option B: Local */}
              <div className="bg-black/30 rounded-lg p-3 space-y-1.5">
                <p className="text-[11px] text-blue-400 font-semibold">🖥️ วิธีที่ 2 — Local (ต้องมี C++ Build Tools)</p>
                <div className="font-mono text-[11px] text-white/50 pl-3 space-y-0.5">
                  <p>pip install insightface onnxruntime opencv-python</p>
                  <p className="text-white/30"># ใน .env:</p>
                  <p>FACE_SWAP_PROVIDER=local</p>
                </div>
              </div>
            </div>
          )}

          {/* Disclosure notice for real swaps */}
          {!isMockResult && (
            <div className="rounded-xl border border-amber-500/20 bg-amber-500/5 py-2 px-3">
              <p className="text-xs text-amber-400/80 text-center">
                This content contains AI-generated face swap. Please disclose when sharing.
              </p>
            </div>
          )}

          <VideoPlayer
            url={outputUrl}
            showWatermark={showWatermark}
            onWatermarkChange={setShowWatermark}
          />
        </div>
      )}
    </div>
  )
}
