import { useState, useEffect, useRef, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { Shield } from 'lucide-react'

// Generate a simple fingerprint cookie
function setFpCookie() {
  if (document.cookie.includes('_fp=')) return
  const fp = Math.random().toString(36).slice(2) + Date.now().toString(36)
  document.cookie = `_fp=${fp}; path=/; SameSite=Lax; max-age=86400`
}

export function BankLogin() {
  const navigate = useNavigate()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  // Honeypot field — hidden from humans, bots will fill it
  const [honeypot, setHoneypot] = useState('')

  // Human behavior tracking
  const mountTime = useRef(Date.now())
  const mouseMoves = useRef(0)
  const keyPresses = useRef(0)
  const clicks = useRef(0)
  const hasScrolled = useRef(false)
  const hasFocused = useRef(false)

  useEffect(() => {
    // Set fingerprint cookie
    setFpCookie()

    // Send page-load beacon so the proxy knows a real browser loaded the page
    fetch('/api/page-beacon', { method: 'POST', credentials: 'include' }).catch(() => {})

    // Track mouse movement
    const onMouseMove = () => { mouseMoves.current++ }
    const onKeyDown = () => { keyPresses.current++ }
    const onClick = () => { clicks.current++ }
    const onScroll = () => { hasScrolled.current = true }

    document.addEventListener('mousemove', onMouseMove)
    document.addEventListener('keydown', onKeyDown)
    document.addEventListener('click', onClick)
    window.addEventListener('scroll', onScroll)

    return () => {
      document.removeEventListener('mousemove', onMouseMove)
      document.removeEventListener('keydown', onKeyDown)
      document.removeEventListener('click', onClick)
      window.removeEventListener('scroll', onScroll)
    }
  }, [])

  async function handleSubmit(e: FormEvent) {
    e.preventDefault()
    setError('')
    setLoading(true)

    const timeOnPage = Date.now() - mountTime.current

    try {
      const res = await fetch('/api/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify({
          username,
          password,
          // Honeypot — should be empty for humans
          website: honeypot,
          // Human behavior signals
          _human_signals: {
            mouse_moves: mouseMoves.current,
            key_presses: keyPresses.current,
            clicks: clicks.current,
            has_scrolled: hasScrolled.current,
            has_focused: hasFocused.current,
            time_on_page_ms: timeOnPage,
          },
        }),
      })
      const data = await res.json()

      if (data.status === 'success') {
        localStorage.setItem('bank_token', data.token)
        localStorage.setItem('bank_user', JSON.stringify(data.user))
        navigate('/bank')
      } else {
        setError(data.message || 'Login failed')
      }
    } catch {
      setError('Connection error. Please try again.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-blue-50 via-white to-blue-100 flex items-center justify-center p-4">
      <div className="w-full max-w-md">
        {/* Bank branding */}
        <div className="text-center mb-8">
          <div className="inline-flex items-center justify-center w-16 h-16 bg-blue-600 rounded-2xl mb-4 shadow-lg">
            <Shield className="w-8 h-8 text-white" />
          </div>
          <h1 className="text-3xl font-bold text-gray-900">Shadow Bank</h1>
          <p className="text-gray-500 mt-1">Secure Online Banking</p>
        </div>

        {/* Login card */}
        <div className="bg-white rounded-2xl shadow-xl p-8 border border-gray-100">
          <h2 className="text-xl font-semibold text-gray-800 mb-6">Sign in to your account</h2>

          {error && (
            <div className="mb-4 p-3 bg-red-50 border border-red-200 rounded-lg text-red-700 text-sm">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-5">
            {/* Honeypot field — visually hidden, bots will auto-fill it */}
            <div aria-hidden="true" style={{ position: 'absolute', left: '-9999px', top: '-9999px', opacity: 0, height: 0, overflow: 'hidden' }}>
              <label htmlFor="website">Website</label>
              <input
                id="website"
                name="website"
                type="text"
                tabIndex={-1}
                autoComplete="off"
                value={honeypot}
                onChange={(e) => setHoneypot(e.target.value)}
              />
            </div>

            <div>
              <label htmlFor="username" className="block text-sm font-medium text-gray-700 mb-1">
                Username
              </label>
              <input
                id="username"
                name="username"
                type="text"
                required
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                onFocus={() => { hasFocused.current = true }}
                className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500 outline-none transition text-gray-900 bg-white"
                placeholder="Enter your username"
              />
            </div>

            <div>
              <label htmlFor="password" className="block text-sm font-medium text-gray-700 mb-1">
                Password
              </label>
              <input
                id="password"
                name="password"
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500 outline-none transition text-gray-900 bg-white"
                placeholder="Enter your password"
              />
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full bg-blue-600 text-white py-3 rounded-lg font-medium hover:bg-blue-700 transition disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {loading ? 'Signing in...' : 'Sign In'}
            </button>
          </form>
        </div>

        <p className="text-center text-xs text-gray-400 mt-6">
          Shadow Bank &copy; 2025 &mdash; Demo Environment
        </p>
      </div>
    </div>
  )
}
