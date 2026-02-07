import { Fingerprint, Globe, Zap, AlertTriangle, Cookie, Code } from 'lucide-react'
import { useDashboardStore } from '../stores/dashboardStore'

const signalIcons: Record<string, typeof Fingerprint> = {
  honeypot: Fingerprint,
  'bot-ua': Globe,
  'attack-mode': Zap,
  'rate-limit': AlertTriangle,
  'no-cookies': Cookie,
  injection: Code,
}

const signalColors: Record<string, string> = {
  honeypot: '#ff3366',
  'bot-ua': '#ffaa00',
  'attack-mode': '#ff3366',
  'rate-limit': '#ffaa00',
  'no-cookies': '#5b6ef1',
  injection: '#ff3366',
}

function timeAgo(ts: string) {
  try {
    const diff = Date.now() - new Date(ts).getTime()
    const secs = Math.floor(diff / 1000)
    if (secs < 60) return `${secs}s ago`
    const mins = Math.floor(secs / 60)
    if (mins < 60) return `${mins}m ago`
    return `${Math.floor(mins / 60)}h ago`
  } catch {
    return ''
  }
}

export function ThreatSignals() {
  const logs = useDashboardStore((s) => s.logs)

  const signals = logs
    .filter((l) => l.is_shadow && l.signals.length > 0)
    .flatMap((l) =>
      l.signals.map((sig) => ({
        ...sig,
        timestamp: l.timestamp,
        id: `${l.id}-${sig.type}`,
      }))
    )
    .slice(0, 20)

  return (
    <div className="rounded-xl border border-white/5 bg-[#0a0a1a] overflow-hidden">
      <div className="px-5 py-4 border-b border-white/5">
        <h2 className="text-sm font-bold tracking-tight">Threat Signals</h2>
      </div>
      <div className="max-h-[300px] overflow-y-auto divide-y divide-white/[0.03]">
        {signals.length === 0 ? (
          <div className="px-5 py-8 text-center text-white/30 text-sm">No threat signals detected</div>
        ) : (
          signals.map((sig) => {
            const Icon = signalIcons[sig.type] || AlertTriangle
            const color = signalColors[sig.type] || '#ffaa00'
            return (
              <div key={sig.id} className="px-5 py-3 flex items-start gap-3 animate-fade-in-up">
                <Icon className="w-4 h-4 flex-shrink-0 mt-0.5" style={{ color }} />
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="text-[10px] font-mono font-bold uppercase" style={{ color }}>
                      {sig.type}
                    </span>
                    <span className="text-[10px] text-white/20">{timeAgo(sig.timestamp)}</span>
                  </div>
                  <p className="text-xs text-white/50 mt-0.5 truncate">{sig.detail}</p>
                </div>
              </div>
            )
          })
        )}
      </div>
    </div>
  )
}
