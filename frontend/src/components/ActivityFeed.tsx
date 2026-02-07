import { useState } from 'react'
import { Shield, ChevronDown } from 'lucide-react'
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
  if (score >= 75) return 'bg-[#ff3366]/20 text-[#ff3366] border-[#ff3366]/30'
  if (score >= 50) return 'bg-[#ffaa00]/20 text-[#ffaa00] border-[#ffaa00]/30'
  if (score >= 25) return 'bg-[#5b6ef1]/20 text-[#5b6ef1] border-[#5b6ef1]/30'
  return 'bg-[#00ff88]/20 text-[#00ff88] border-[#00ff88]/30'
}

const stageConfig = {
  real:      { label: 'REAL',      color: '#00ff88' },
  monitor:   { label: 'MONITOR',   color: '#5b6ef1' },
  challenge: { label: 'CHALLENGE', color: '#ffaa00' },
  shadow:    { label: 'SHADOW',    color: '#ff3366' },
} as const

const tierStyles: Record<string, string> = {
  definitive: 'bg-[#ff3366]/20 text-[#ff3366]',
  active: 'bg-[#ffaa00]/20 text-[#ffaa00]',
  passive: 'bg-[#5b6ef1]/10 text-[#5b6ef1]',
}

function stageBadge(stage?: string, isShadow?: boolean) {
  const key = stage || (isShadow ? 'shadow' : 'real')
  const cfg = stageConfig[key as keyof typeof stageConfig] || stageConfig.real
  return (
    <span
      className="text-[10px] font-bold px-2 py-0.5 rounded"
      style={{ backgroundColor: `${cfg.color}15`, color: cfg.color }}
    >
      {cfg.label}
    </span>
  )
}

export function ActivityFeed() {
  const logs = useDashboardStore((s) => s.logs)
  const [expandedId, setExpandedId] = useState<string | null>(null)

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
          logs.map((entry) => {
            const isExpanded = expandedId === entry.id
            const stageKey = (entry.stage || (entry.is_shadow ? 'shadow' : 'real')) as keyof typeof stageConfig
            const stageColor = stageConfig[stageKey]?.color || '#00ff88'

            return (
              <div key={entry.id} className="animate-fade-in-up">
                <button
                  onClick={() => setExpandedId(isExpanded ? null : entry.id)}
                  className="w-full px-5 py-3 flex items-center gap-3 hover:bg-white/[0.02] transition-colors text-left"
                >
                  <Shield className="w-4 h-4 flex-shrink-0" style={{ color: stageColor }} />
                  <span className="text-[10px] font-mono text-white/30 flex-shrink-0">
                    {entry.session_id.slice(0, 8)}
                  </span>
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
                  {stageBadge(entry.stage, entry.is_shadow)}
                  <ChevronDown
                    className={`w-3.5 h-3.5 text-white/20 flex-shrink-0 transition-transform ${isExpanded ? 'rotate-180' : ''}`}
                  />
                </button>

                {isExpanded && (
                  <div className="px-5 pb-3 pt-0 space-y-2">
                    <div className="rounded-lg border border-white/5 bg-white/[0.02] p-3 grid grid-cols-2 gap-x-6 gap-y-1.5">
                      <div>
                        <span className="text-[10px] text-white/30">Session ID</span>
                        <p className="text-[11px] font-mono text-white/70">{entry.session_id}</p>
                      </div>
                      <div>
                        <span className="text-[10px] text-white/30">IP Address</span>
                        <p className="text-[11px] font-mono text-white/70">{entry.ip}</p>
                      </div>
                      <div>
                        <span className="text-[10px] text-white/30">Threat Score</span>
                        <p className="text-[11px] font-mono font-bold" style={{ color: stageColor }}>
                          {entry.threat_score} / 100
                        </p>
                      </div>
                      <div>
                        <span className="text-[10px] text-white/30">User Agent</span>
                        <p className="text-[11px] font-mono text-white/70 truncate" title={entry.user_agent}>
                          {entry.user_agent}
                        </p>
                      </div>
                    </div>

                    {entry.signals.length > 0 && (
                      <div className="rounded-lg border border-white/5 bg-white/[0.02] p-3">
                        <p className="text-[10px] font-bold text-white/40 uppercase mb-1.5">Signals ({entry.signals.length})</p>
                        <div className="space-y-1">
                          {entry.signals.map((sig, i) => (
                            <div key={i} className="flex items-center gap-2">
                              <span className={`text-[9px] font-bold px-1.5 py-0.5 rounded uppercase ${tierStyles[sig.tier || 'passive']}`}>
                                {sig.tier || 'passive'}
                              </span>
                              <span className="text-[10px] font-mono font-bold text-white/60">{sig.type}</span>
                              <span className="text-[10px] text-white/30 truncate">{sig.detail}</span>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                )}
              </div>
            )
          })
        )}
      </div>
    </div>
  )
}
