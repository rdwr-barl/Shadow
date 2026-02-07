import { Activity, ShieldCheck, Ghost, AlertTriangle } from 'lucide-react'
import { useDashboardStore } from '../stores/dashboardStore'

const cards = [
  { key: 'total_requests' as const, label: 'TOTAL REQUESTS', icon: Activity, color: '#5b6ef1' },
  { key: 'legit_requests' as const, label: 'LEGITIMATE', icon: ShieldCheck, color: '#00ff88' },
  { key: 'shadow_requests' as const, label: 'SHADOW MODE', icon: Ghost, color: '#ffaa00' },
  { key: 'attacks_diverted' as const, label: 'ATTACKS DIVERTED', icon: AlertTriangle, color: '#ff3366' },
]

export function StatsCards() {
  const stats = useDashboardStore((s) => s.stats)

  return (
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
  )
}
