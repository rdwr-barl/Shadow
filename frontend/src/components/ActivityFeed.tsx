import { Shield } from 'lucide-react'
import { useDashboardStore } from '../stores/dashboardStore'

function formatTime(ts: string) {
  try {
    const d = new Date(ts)
    return d.toLocaleTimeString('en-US', { hour12: false })
  } catch {
    return ts
  }
}

function scoreBadgeColor(score: number) {
  if (score >= 5) return 'bg-[#ff3366]/20 text-[#ff3366] border-[#ff3366]/30'
  if (score >= 3) return 'bg-[#ffaa00]/20 text-[#ffaa00] border-[#ffaa00]/30'
  return 'bg-[#00ff88]/20 text-[#00ff88] border-[#00ff88]/30'
}

export function ActivityFeed() {
  const logs = useDashboardStore((s) => s.logs)

  return (
    <div className="rounded-xl border border-white/5 bg-[#0a0a1a] overflow-hidden">
      <div className="px-5 py-4 border-b border-white/5 flex items-center justify-between">
        <h2 className="text-sm font-bold tracking-tight">Live Activity Feed</h2>
        <div className="flex items-center gap-2">
          <span className="w-1.5 h-1.5 rounded-full bg-[#00ff88] shadow-[0_0_6px_#00ff88]" />
          <span className="text-[10px] font-mono font-bold text-[#00ff88]">LIVE</span>
        </div>
      </div>
      <div className="max-h-[400px] overflow-y-auto divide-y divide-white/[0.03]">
        {logs.length === 0 ? (
          <div className="px-5 py-12 text-center text-white/30 text-sm">
            Waiting for incoming requests...
          </div>
        ) : (
          logs.map((entry) => (
            <div
              key={entry.id}
              className="px-5 py-3 flex items-center gap-3 animate-fade-in-up hover:bg-white/[0.02] transition-colors"
            >
              <Shield
                className="w-4 h-4 flex-shrink-0"
                style={{ color: entry.is_shadow ? '#ff3366' : '#00ff88' }}
              />
              <span className="text-xs font-mono text-white/40 w-[70px] flex-shrink-0">
                {formatTime(entry.timestamp)}
              </span>
              <span className="text-[10px] font-mono font-bold px-1.5 py-0.5 rounded bg-white/5 text-white/60 flex-shrink-0">
                {entry.method}
              </span>
              <span className="text-xs text-white/70 truncate flex-1 font-mono">{entry.path}</span>
              <span
                className={`text-[10px] font-mono font-bold px-2 py-0.5 rounded-full border ${scoreBadgeColor(entry.threat_score)}`}
              >
                {entry.threat_score}
              </span>
              <span
                className={`text-[10px] font-bold px-2 py-0.5 rounded ${
                  entry.is_shadow
                    ? 'bg-[#ff3366]/10 text-[#ff3366]'
                    : 'bg-[#00ff88]/10 text-[#00ff88]'
                }`}
              >
                {entry.is_shadow ? 'SHADOW' : 'LEGIT'}
              </span>
            </div>
          ))
        )}
      </div>
    </div>
  )
}
