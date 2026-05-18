import { useEffect, useState } from 'react'
import { Navigate, useLocation } from 'react-router-dom'
import { isAuthenticated, validateSession } from '../utils/auth'

export default function ProtectedRoute({ children }) {
  const location = useLocation()
  const [status, setStatus] = useState('loading') // loading | ok | fail

  useEffect(() => {
    let cancelled = false
    ;(async () => {
      if (!isAuthenticated()) {
        if (!cancelled) setStatus('fail')
        return
      }
      // มี token แล้วให้เข้าได้ทันที ตรวจ session เบื้องหลัง
      if (!cancelled) setStatus('ok')
      validateSession().catch(() => {})
    })()
    return () => { cancelled = true }
  }, [])

  if (status === 'loading') {
    return (
      <div className="min-h-dvh flex items-center justify-center">
        <svg className="w-8 h-8 animate-spin text-brand-400" fill="none" viewBox="0 0 24 24">
          <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
          <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
        </svg>
      </div>
    )
  }

  if (status === 'fail') {
    return <Navigate to="/login" state={{ from: location }} replace />
  }

  return children
}
