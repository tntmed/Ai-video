import { useState } from 'react'

export default function VideoPlayer({ url, showWatermark = true, onWatermarkChange }) {
  const [isLoading, setIsLoading] = useState(true)
  const [hasError, setHasError] = useState(false)

  if (!url) return null

  return (
    <div className="space-y-3">
      {/* Player */}
      <div className="relative rounded-2xl overflow-hidden bg-black aspect-video">
        {isLoading && !hasError && (
          <div className="absolute inset-0 flex items-center justify-center bg-surface-900">
            <div className="flex flex-col items-center gap-2">
              <div className="w-8 h-8 border-2 border-brand-500 border-t-transparent rounded-full animate-spin" />
              <span className="text-xs text-white/40">Loading video…</span>
            </div>
          </div>
        )}

        {hasError && (
          <div className="absolute inset-0 flex items-center justify-center bg-surface-900">
            <div className="text-center space-y-2">
              <span className="text-3xl">⚠️</span>
              <p className="text-sm text-white/50">Could not load video</p>
              <a
                href={url}
                target="_blank"
                rel="noopener noreferrer"
                className="text-xs text-brand-400 underline"
              >
                Open directly
              </a>
            </div>
          </div>
        )}

        <video
          key={url}
          src={url}
          controls
          playsInline
          className={`w-full h-full object-contain ${isLoading ? 'opacity-0' : 'opacity-100'} transition-opacity duration-300`}
          onCanPlay={() => setIsLoading(false)}
          onError={() => { setIsLoading(false); setHasError(true) }}
        />

        {showWatermark && !hasError && (
          <div className="watermark-overlay">AI Generated</div>
        )}
      </div>

      {/* Controls */}
      <div className="flex items-center justify-between gap-3 flex-wrap">
        {/* Watermark toggle */}
        {onWatermarkChange && (
          <label className="flex items-center gap-2 cursor-pointer select-none">
            <div
              onClick={() => onWatermarkChange(!showWatermark)}
              className={`relative w-9 h-5 rounded-full transition-colors duration-200 ${
                showWatermark ? 'bg-brand-600' : 'bg-white/10'
              }`}
            >
              <div
                className={`absolute top-0.5 w-4 h-4 bg-white rounded-full shadow transition-transform duration-200 ${
                  showWatermark ? 'translate-x-4' : 'translate-x-0.5'
                }`}
              />
            </div>
            <span className="text-xs text-white/50">Show watermark</span>
          </label>
        )}

        {/* Download */}
        <a
          href={url}
          download
          target="_blank"
          rel="noopener noreferrer"
          className="btn-primary text-sm py-2 ml-auto"
        >
          <svg className="w-4 h-4" fill="none" stroke="currentColor" strokeWidth={2} viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" d="M3 16.5v2.25A2.25 2.25 0 0 0 5.25 21h13.5A2.25 2.25 0 0 0 21 18.75V16.5M16.5 12 12 16.5m0 0L7.5 12m4.5 4.5V3" />
          </svg>
          Download
        </a>
      </div>
    </div>
  )
}
