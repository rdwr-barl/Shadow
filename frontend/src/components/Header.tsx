import { Shield } from 'lucide-react'
import { useDashboardStore } from '../stores/dashboardStore'

export function Header() {
  const isConnected = useDashboardStore((s) => s.isConnected)

  return (
    <header className="sticky top-0 z-50 backdrop-blur-xl bg-[#050510]/80 border-b border-white/5">
      <div className="max-w-7xl mx-auto px-4 h-16 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="p-2 rounded-lg bg-[#5b6ef1]/10 border border-[#5b6ef1]/20">
            <Shield className="w-6 h-6 text-[#5b6ef1]" />
          </div>
          <div>
            <h1 className="text-lg font-bold tracking-tight leading-tight">ShadowSecurity</h1>
            <p className="text-xs text-white/40 leading-tight">AI-Powered Deception Defense</p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <span
            className={`w-2 h-2 rounded-full ${
              isConnected ? 'bg-[#00ff88] shadow-[0_0_8px_#00ff88]' : 'bg-[#ff3366]'
            }`}
            style={{ animation: isConnected ? 'pulse-glow 2s ease-in-out infinite' : 'none' }}
          />
          <span className={`text-xs font-mono font-bold ${isConnected ? 'text-[#00ff88]' : 'text-[#ff3366]'}`}>
            {isConnected ? 'LIVE' : 'OFFLINE'}
          </span>
        </div>
      </div>
    </header>
  )
}
