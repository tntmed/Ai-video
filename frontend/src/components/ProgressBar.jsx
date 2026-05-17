const STATUS_LABELS = {
  pending:    'Queued…',
  processing: 'Generating…',
  completed:  'Complete',
  failed:     'Failed',
}

const STATUS_COLORS = {
  pending:    'from-white/30 to-white/20',
  processing: 'from-brand-500 to-violet-500',
  completed:  'from-emerald-500 to-teal-400',
  failed:     'from-red-500 to-rose-500',
}

export default function ProgressBar({ progress = 0, status = 'processing' }) {
  const isAnimating = status === 'processing' && progress > 0 && progress < 100

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between text-xs">
        <span className={`font-medium ${status === 'failed' ? 'text-red-400' : 'text-white/60'}`}>
          {STATUS_LABELS[status] ?? 'Processing…'}
        </span>
        <span className="text-white/40 tabular-nums">{Math.round(progress)}%</span>
      </div>

      <div className="progress-bar">
        <div
          className={`progress-fill bg-gradient-to-r ${STATUS_COLORS[status] ?? STATUS_COLORS.processing} ${
            isAnimating ? 'animate-pulse-slow' : ''
          }`}
          style={{ width: `${Math.max(4, progress)}%` }}
        />
      </div>

      {status === 'processing' && (
        <p className="text-[11px] text-white/30 text-center">
          This may take 1–3 minutes. Stay on this page.
        </p>
      )}
    </div>
  )
}
