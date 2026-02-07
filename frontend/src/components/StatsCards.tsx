import { Activity, ShieldCheck, Ghost, AlertTriangle } from 'lucide-react'
import { useDashboardStore } from '../stores/dashboardStore'

const cards = [
  { key: 'total_requests' as const, label: 'TOTAL REQUESTS', icon: Activity, color: '#5b6ef1' },
  { key: 'legit_requests' as const, label: 'LEGITIMATE', icon: ShieldCheck, color: '#00ff88' },
  { key: 'shadow_requests' as const, label: 'SHADOW MODE', icon: Ghost, color: '#ffaa00' },
  { key: 'attacks_diverted' as const, label: 'ATTACKS DIVERTED', icon: AlertTriangle, color: '#ff3366' },
]

const stages = [
  { key: 'real' as const, label: 'REAL', color: '#00ff88' },
  { key: 'monitor' as const, label: 'MONITOR', color: '#5b6ef1' },
  { key: 'challenge' as const, label: 'CHALLENGE', color: '#ffaa00' },
  { key: 'shadow' as const, label: 'SHADOW', color: '#ff3366' },
]

export function StatsCards() {
  const stats = useDashboardStore((s) => s.stats)
  const byStage = stats.by_stage
  const total = byStage ? byStage.real + byStage.monitor + byStage.challenge + byStage.shadow : 0

  return (
    <div className="space-y-3">
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {cards.map(({ key, label, icon: Icon, color }) => (
          <div
            key={key}
            className="relative overflow-hidden rounded-xl border border-white/5 bg-[#0a0a1a] p-5"
            style={{ boxShadow: `0 0 20px ${color}20` }}
          >
            <div className="flex items-center gap-3 mb-3">
              <Icon className="w-5 h-5" style={{ color }} />
              <span className="text-[10px] font-mono font-bold tracking-widest text-white/50 uppercase">
                {label}
              </span>
            </div>
            <p className="text-3xl font-bold font-mono" style={{ color }}>
              {stats[key].toLocaleString()}
            </p>
          </div>
        ))}
      </div>

      {byStage && total > 0 && (
        <div className="rounded-xl border border-white/5 bg-[#0a0a1a] p-4">
          <p className="text-[10px] font-mono font-bold tracking-widest text-white/50 uppercase mb-3">
            Stage Distribution
          </p>
          <div className="flex h-6 rounded-full overflow-hidden">
            {stages.map(({ key, color }) => {
              const pct = (byStage[key] / total) * 100
              if (pct === 0) return null
              return (
                <div
                  key={key}
                  className="h-full transition-all duration-500"
                  style={{ width: `${pct}%`, backgroundColor: color }}
                />
              )
            })}
          </div>
          <div className="flex gap-4 mt-2">
            {stages.map(({ key, label, color }) => (
              <div key={key} className="flex items-center gap-1.5">
                <span className="w-2 h-2 rounded-full" style={{ backgroundColor: color }} />
                <span className="text-[10px] font-mono text-white/50">
                  {label} {byStage[key]}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
