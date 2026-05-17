import { useState, useEffect, useCallback } from 'react'
import { getHistory, deleteHistoryItem } from '../utils/api'

const STATUS_BADGE = {
  completed:  { cls: 'bg-emerald-500/15 text-emerald-400', label: 'Done' },
  processing: { cls: 'bg-brand-500/15 text-brand-400',    label: 'Processing' },
  failed:     { cls: 'bg-red-500/15 text-red-400',        label: 'Failed' },
  pending:    { cls: 'bg-white/10 text-white/40',          label: 'Queued' },
}

const TYPE_BADGE = {
  text_to_video: { cls: 'bg-violet-500/15 text-violet-400', label: 'Text→Video' },
  face_swap:     { cls: 'bg-pink-500/15 text-pink-400',     label: 'Face Swap' },
}

function formatDate(dateStr) {
  if (!dateStr) return ''
  const d = new Date(dateStr)
  return d.toLocaleString(undefined, {
    month: 'short', day: 'numeric',
    hour: '2-digit', minute: '2-digit',
  })
}

export default function VideoHistory() {
  const [items, setItems]       = useState([])
  const [total, setTotal]       = useState(0)
  const [loading, setLoading]   = useState(true)
  const [error, setError]       = useState(null)
  const [deleting, setDeleting] = useState(null)
  const [expanded, setExpanded] = useState(null)

  const load = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const data = await getHistory()
      setItems(data.items)
      setTotal(data.total)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { load() }, [load])

  const handleDelete = async (taskId) => {
    setDeleting(taskId)
    try {
      await deleteHistoryItem(taskId)
      setItems((prev) => prev.filter((i) => i.task_id !== taskId))
      setTotal((prev) => prev - 1)
      if (expanded === taskId) setExpanded(null)
    } catch (err) {
      alert(`Delete failed: ${err.message}`)
    } finally {
      setDeleting(null)
    }
  }

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center gap-3 py-20 text-white/30">
        <div className="w-8 h-8 border-2 border-white/20 border-t-white/60 rounded-full animate-spin" />
        <span className="text-sm">Loading history…</span>
      </div>
    )
  }

  if (error) {
    return (
      <div className="card border-red-500/20 bg-red-500/5 text-center space-y-3">
        <p className="text-sm text-red-400">Failed to load history</p>
        <p className="text-xs text-white/40">{error}</p>
        <button className="btn-secondary text-sm mx-auto" onClick={load}>Retry</button>
      </div>
    )
  }

  if (items.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center gap-4 py-24 text-center">
        <span className="text-5xl opacity-30">🎬</span>
        <div>
          <p className="text-white/50 font-medium">No videos yet</p>
          <p className="text-xs text-white/30 mt-1">Generated videos will appear here</p>
        </div>
      </div>
    )
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="font-bold text-base">History</h2>
        <span className="text-xs text-white/30">{total} video{total !== 1 ? 's' : ''}</span>
      </div>

      <div className="space-y-3">
        {items.map((item) => {
          const status = STATUS_BADGE[item.status] ?? STATUS_BADGE.pending
          const type   = TYPE_BADGE[item.type]    ?? TYPE_BADGE.text_to_video
          const isExpanded = expanded === item.task_id

          return (
            <div key={item.task_id} className="card space-y-3">
              {/* Top row */}
              <div className="flex items-start gap-3">
                {/* Thumbnail / icon */}
                <div
                  className="w-16 h-12 rounded-lg overflow-hidden bg-surface-900 shrink-0 flex items-center justify-center cursor-pointer"
                  onClick={() => item.status === 'completed' && setExpanded(isExpanded ? null : item.task_id)}
                >
                  {item.output_url ? (
                    <video src={item.output_url} className="w-full h-full object-cover" muted playsInline />
                  ) : (
                    <span className="text-xl opacity-30">{item.type === 'face_swap' ? '🎭' : '🎥'}</span>
                  )}
                </div>

                {/* Info */}
                <div className="flex-1 min-w-0">
                  <p className="text-sm font-medium truncate leading-snug">
                    {item.original_idea || item.kling_prompt || item.task_id.slice(0, 16) + '…'}
                  </p>
                  <p className="text-xs text-white/30 mt-0.5">{formatDate(item.created_at)}</p>
                  <div className="flex gap-1.5 mt-1.5 flex-wrap">
                    <span className={`badge ${type.cls}`}>{type.label}</span>
                    <span className={`badge ${status.cls}`}>{status.label}</span>
                  </div>
                </div>

                {/* Actions */}
                <div className="flex items-center gap-1 shrink-0">
                  {item.output_url && (
                    <a
                      href={item.output_url}
                      download
                      target="_blank"
                      rel="noopener noreferrer"
                      className="p-2 rounded-lg text-white/40 hover:text-brand-400 hover:bg-brand-500/10 transition-colors"
                      title="Download"
                    >
                      <svg className="w-4 h-4" fill="none" stroke="currentColor" strokeWidth={2} viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" d="M3 16.5v2.25A2.25 2.25 0 0 0 5.25 21h13.5A2.25 2.25 0 0 0 21 18.75V16.5M16.5 12 12 16.5m0 0L7.5 12m4.5 4.5V3" />
                      </svg>
                    </a>
                  )}
                  <button
                    className="p-2 rounded-lg text-white/30 hover:text-red-400 hover:bg-red-500/10 transition-colors disabled:opacity-50"
                    onClick={() => handleDelete(item.task_id)}
                    disabled={deleting === item.task_id}
                    title="Delete"
                  >
                    {deleting === item.task_id ? (
                      <div className="w-4 h-4 border border-current border-t-transparent rounded-full animate-spin" />
                    ) : (
                      <svg className="w-4 h-4" fill="none" stroke="currentColor" strokeWidth={2} viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" d="M14.74 9l-.346 9m-4.788 0L9.26 9m9.968-3.21c.342.052.682.107 1.022.166m-1.022-.165L18.16 19.673a2.25 2.25 0 0 1-2.244 2.077H8.084a2.25 2.25 0 0 1-2.244-2.077L4.772 5.79m14.456 0a48.108 48.108 0 0 0-3.478-.397m-12 .562c.34-.059.68-.114 1.022-.165m0 0a48.11 48.11 0 0 1 3.478-.397m7.5 0v-.916c0-1.18-.91-2.164-2.09-2.201a51.964 51.964 0 0 0-3.32 0c-1.18.037-2.09 1.022-2.09 2.201v.916m7.5 0a48.667 48.667 0 0 0-7.5 0" />
                      </svg>
                    )}
                  </button>
                </div>
              </div>

              {/* Expanded video preview */}
              {isExpanded && item.output_url && (
                <div className="rounded-xl overflow-hidden bg-black aspect-video">
                  <video
                    src={item.output_url}
                    controls
                    playsInline
                    className="w-full h-full object-contain"
                  />
                </div>
              )}

              {/* Error message */}
              {item.status === 'failed' && (
                <p className="text-xs text-red-400/70 bg-red-500/5 rounded-lg px-3 py-2">
                  Generation failed. Try regenerating from Studio.
                </p>
              )}
            </div>
          )
        })}
      </div>
    </div>
  )
}
