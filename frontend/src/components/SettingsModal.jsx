import { useState, useEffect } from 'react'
import {
  saveCredentials, getCredentials, clearCredentials,
  VIDEO_PROVIDERS,
} from '../utils/credentials'

function EyeIcon({ open }) {
  return open ? (
    <svg className="w-4 h-4" fill="none" stroke="currentColor" strokeWidth={1.8} viewBox="0 0 24 24">
      <path strokeLinecap="round" strokeLinejoin="round" d="M2.036 12.322a1.012 1.012 0 0 1 0-.639C3.423 7.51 7.36 4.5 12 4.5c4.638 0 8.573 3.007 9.963 7.178.07.207.07.431 0 .639C20.577 16.49 16.64 19.5 12 19.5c-4.638 0-8.573-3.007-9.963-7.178Z" />
      <path strokeLinecap="round" strokeLinejoin="round" d="M15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z" />
    </svg>
  ) : (
    <svg className="w-4 h-4" fill="none" stroke="currentColor" strokeWidth={1.8} viewBox="0 0 24 24">
      <path strokeLinecap="round" strokeLinejoin="round" d="M3.98 8.223A10.477 10.477 0 0 0 1.934 12C3.226 16.338 7.244 19.5 12 19.5c.993 0 1.953-.138 2.863-.395M6.228 6.228A10.451 10.451 0 0 1 12 4.5c4.756 0 8.773 3.162 10.065 7.498a10.522 10.522 0 0 1-4.293 5.774M6.228 6.228 3 3m3.228 3.228 3.65 3.65m7.894 7.894L21 21m-3.228-3.228-3.65-3.65m0 0a3 3 0 1 0-4.243-4.243m4.242 4.242L9.88 9.88" />
    </svg>
  )
}

function SecretField({ label, value, onChange, placeholder }) {
  const [show, setShow] = useState(false)
  return (
    <div>
      <label className="label">{label}</label>
      <div className="relative">
        <input
          type={show ? 'text' : 'password'}
          className="input pr-10"
          placeholder={placeholder}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          autoComplete="off"
          spellCheck={false}
        />
        <button
          type="button"
          className="absolute right-3 top-1/2 -translate-y-1/2 text-white/30 hover:text-white/60"
          onClick={() => setShow((s) => !s)}
        >
          <EyeIcon open={show} />
        </button>
      </div>
    </div>
  )
}

export default function SettingsModal({ open, onClose }) {
  const [form, setForm]   = useState(getCredentials())
  const [saved, setSaved] = useState(false)

  useEffect(() => {
    if (open) { setForm(getCredentials()); setSaved(false) }
  }, [open])

  const set = (key) => (val) => setForm((f) => ({ ...f, [key]: val }))

  const handleSave = () => {
    saveCredentials(form)
    setSaved(true)
    setTimeout(() => { setSaved(false); onClose() }, 800)
  }

  const handleClear = () => {
    clearCredentials()
    setForm({ openrouter: '', klingId: '', klingSecret: '', replicate: '', videoProvider: 'mock' })
  }

  if (!open) return null

  const provider    = form.videoProvider || 'mock'
  const providerCfg = VIDEO_PROVIDERS.find((p) => p.value === provider) || VIDEO_PROVIDERS[0]

  return (
    <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center">
      <div className="absolute inset-0 bg-black/60 backdrop-blur-sm" onClick={onClose} />

      <div className="relative w-full max-w-lg bg-surface-900 border border-white/[0.08] rounded-t-3xl sm:rounded-2xl shadow-2xl p-6 space-y-5 max-h-[90dvh] overflow-y-auto">
        <div className="w-10 h-1 bg-white/15 rounded-full mx-auto sm:hidden mb-2" />

        {/* Header */}
        <div className="flex items-center justify-between">
          <div>
            <h2 className="font-bold text-base">API Credentials</h2>
            <p className="text-xs text-white/40 mt-0.5">Stored locally in your browser</p>
          </div>
          <button onClick={onClose} className="text-white/30 hover:text-white/60 p-1">
            <svg className="w-5 h-5" fill="none" stroke="currentColor" strokeWidth={2} viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" d="M6 18 18 6M6 6l12 12" />
            </svg>
          </button>
        </div>

        {/* ── Video Provider selector ───────────────────────────────────── */}
        <div className="space-y-2">
          <label className="label">Text-to-Video Provider</label>
          <div className="grid grid-cols-2 gap-2">
            {VIDEO_PROVIDERS.map((p) => (
              <button
                key={p.value}
                onClick={() => set('videoProvider')(p.value)}
                className={`py-2.5 px-3 rounded-xl text-xs font-semibold text-left transition-all border ${
                  provider === p.value
                    ? 'bg-brand-600/20 border-brand-500/60 text-brand-300'
                    : 'bg-white/5 border-white/10 text-white/50 hover:border-white/20'
                }`}
              >
                {p.value === 'mock'       && '🔶 '}
                {p.value === 'openrouter' && '⚡ '}
                {p.value === 'kling'      && '🎬 '}
                {p.value === 'replicate'  && '☁️ '}
                {p.label}
              </button>
            ))}
          </div>

          {/* Per-provider hint */}
          {provider === 'mock' && (
            <p className="text-[11px] text-amber-400/80 mt-1">
              ใช้ข้อมูลจำลอง ไม่หัก token — เหมาะสำหรับทดสอบ
            </p>
          )}
          {provider === 'openrouter' && (
            <p className="text-[11px] text-emerald-400/80 mt-1">
              ใช้ OpenRouter API key เดียว สร้างวิดีโอผ่าน Kling บน OpenRouter
            </p>
          )}
          {provider === 'kling' && (
            <p className="text-[11px] text-blue-400/80 mt-1">
              เชื่อมต่อ Kling API โดยตรง ต้องมี Access Key ID + Secret
            </p>
          )}
          {provider === 'replicate' && (
            <p className="text-[11px] text-violet-400/80 mt-1">
              สร้างวิดีโอผ่าน Replicate — ใช้ key เดียวกับ Face Swap
            </p>
          )}
        </div>

        <div className="border-t border-white/[0.06]" />

        {/* ── OpenRouter ────────────────────────────────────────────────── */}
        <div className="space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <span className="text-xs font-semibold text-white/70 uppercase tracking-wider">OpenRouter</span>
              {providerCfg.needsOpenRouter && (
                <span className="badge bg-brand-500/15 text-brand-400 text-[10px]">ต้องใช้</span>
              )}
            </div>
            <a href="https://openrouter.ai/keys" target="_blank" rel="noopener noreferrer"
              className="text-[11px] text-brand-400 hover:text-brand-300">
              openrouter.ai/keys ↗
            </a>
          </div>
          <SecretField
            label="API Key"
            value={form.openrouter}
            onChange={set('openrouter')}
            placeholder="sk-or-v1-..."
          />
          <p className="text-[11px] text-white/30">
            {provider === 'openrouter'
              ? 'ใช้สำหรับสร้างวิดีโอโดยตรง (Text-to-Video + Prompt generation)'
              : 'ใช้สำหรับสร้าง Kling prompt จากไอเดีย (ไม่บังคับ)'}
          </p>
        </div>

        {/* ── Kling AI — แสดงเฉพาะ provider=kling ────────────────────── */}
        {provider === 'kling' && (
          <>
            <div className="border-t border-white/[0.06]" />
            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-white/70 uppercase tracking-wider">Kling AI</span>
                <a href="https://klingai.com/dev" target="_blank" rel="noopener noreferrer"
                  className="text-[11px] text-brand-400 hover:text-brand-300">
                  klingai.com/dev ↗
                </a>
              </div>
              <SecretField label="Access Key ID"     value={form.klingId}     onChange={set('klingId')}     placeholder="xxxxxxxxxxxxxxxx" />
              <SecretField label="Access Key Secret" value={form.klingSecret} onChange={set('klingSecret')} placeholder="xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx" />
              <p className="text-[11px] text-white/30">เชื่อมต่อ Kling โดยตรง</p>
            </div>
          </>
        )}

        {/* ── Replicate ─────────────────────────────────────────────────── */}
        {(provider === 'replicate' || true) && (
          <>
            <div className="border-t border-white/[0.06]" />
            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <span className="text-xs font-semibold text-white/70 uppercase tracking-wider">Replicate</span>
                  <span className="badge bg-pink-500/15 text-pink-400 text-[10px]">Face Swap</span>
                  {provider === 'replicate' && (
                    <span className="badge bg-brand-500/15 text-brand-400 text-[10px]">Video</span>
                  )}
                </div>
                <a href="https://replicate.com/account/api-tokens" target="_blank" rel="noopener noreferrer"
                  className="text-[11px] text-brand-400 hover:text-brand-300">
                  replicate.com ↗
                </a>
              </div>
              <SecretField
                label="API Token"
                value={form.replicate}
                onChange={set('replicate')}
                placeholder="r8_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
              />
              <p className="text-[11px] text-white/30 leading-relaxed">
                ใช้สำหรับ Face Swap — สมัครฟรี ราคา ~$0.01/วิดีโอ
              </p>
            </div>
          </>
        )}

        {/* Actions */}
        <div className="flex gap-2 pt-1">
          <button className="btn-secondary flex-1 text-sm py-2.5" onClick={handleClear}>ล้างทั้งหมด</button>
          <button className="btn-primary flex-1 text-sm py-2.5" onClick={handleSave}>
            {saved ? '✓ บันทึกแล้ว' : 'บันทึก'}
          </button>
        </div>

        <p className="text-[11px] text-white/25 text-center leading-relaxed">
          Key ของคุณถูกเก็บใน localStorage เท่านั้น ไม่มีการส่งไปยังเซิร์ฟเวอร์อื่น
        </p>
      </div>
    </div>
  )
}
