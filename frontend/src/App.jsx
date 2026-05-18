import { Routes, Route, Navigate } from 'react-router-dom'
import Login from './components/Login'
import AppLayout from './components/AppLayout'
import ProtectedRoute from './components/ProtectedRoute'
import TextToVideo from './components/TextToVideo'
import FaceSwapVideo from './components/FaceSwapVideo'
import VideoHistory from './components/VideoHistory'
import { isAuthenticated } from './utils/auth'

function LoginRoute() {
  if (isAuthenticated()) {
    return <Navigate to="/" replace />
  }
  return <Login />
}

function ProtectedLayout() {
  return (
    <ProtectedRoute>
      <AppLayout />
    </ProtectedRoute>
  )
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginRoute />} />
      <Route element={<ProtectedLayout />}>
        <Route path="/" element={<TextToVideo />} />
        <Route path="/face-swap" element={<FaceSwapVideo />} />
        <Route path="/history" element={<VideoHistory />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
