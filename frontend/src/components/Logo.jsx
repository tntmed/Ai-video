export default function Logo({ className = 'w-14 h-14', alt = 'AI Video' }) {
  return (
    <img
      src="/logo.svg"
      alt={alt}
      className={`${className} rounded-2xl shadow-lg shadow-brand-600/20`}
      width={56}
      height={56}
    />
  )
}
