import { useState } from 'react'
import { Ghost, X, ShieldCheck, ShieldAlert } from 'lucide-react'
import { useDashboardStore } from '../stores/dashboardStore'
import { getCompare } from '../services/api'

interface CompareData {
  real: Record<string, unknown>
  shadow: Record<string, unknown>
}

export function ShadowSessions() {
  const sessions = useDashboardStore((s) => s.shadowSessions)
  const [compare, setCompare] = useState<CompareData | null>(null)
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)

  const handleClick = async (sessionId: string) => {
    setLoading(true)
    setSelectedId(sessionId)
    try {
      const data = await getCompare(sessionId)
      setCompare(data)
    } catch (err) {
      console.error('Compare fetch failed', err)
    } finally {
      setLoading(false)
    }
  }

  const closeCompare = () => {
    setCompare(null)
    setSelectedId(null)
  }

  const realProfile = compare?.real as Record<string, Record<string, unknown>> | undefined
  const shadowProfile = compare?.shadow as Record<string, Record<string, unknown>> | undefined

  return (
    <div className="rounded-xl border border-white/5 bg-[#0a0a1a] overflow-hidden">
      <div className="px-5 py-4 border-b border-white/5 flex items-center justify-between">
        <h2 className="text-sm font-bold tracking-tight">Shadow Sessions</h2>
        <span className="text-[10px] font-mono font-bold px-2 py-0.5 rounded-full bg-[#ffaa00]/10 text-[#ffaa00] border border-[#ffaa00]/20">
          {sessions.length}
        </span>
      </div>

      <div className="max-h-[300px] overflow-y-auto divide-y divide-white/[0.03]">
        {sessions.length === 0 ? (
          <div className="px-5 py-8 text-center text-white/30 text-sm">No shadow sessions yet</div>
        ) : (
          sessions.map((s) => (
            <button
              key={s.session_id}
              onClick={() => handleClick(s.session_id)}
              className={`w-full px-5 py-3 flex items-center gap-3 text-left hover:bg-white/[0.02] transition-colors ${
                selectedId === s.session_id ? 'bg-white/[0.04]' : ''
              }`}
            >
              <Ghost className="w-4 h-4 text-[#ffaa00] flex-shrink-0" />
              <div className="flex-1 min-w-0">
                <p className="text-xs font-bold text-white/80 truncate">{s.name}</p>
                <p className="text-[10px] font-mono text-white/30">{s.session_id.slice(0, 12)}</p>
              </div>
              <span className="text-xs font-mono font-bold text-[#ffaa00]">
                {s.balance.toLocaleString('he-IL', { style: 'currency', currency: 'ILS' })}
              </span>
            </button>
          ))
        )}
      </div>

      {compare && (
        <div className="border-t border-white/5 p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-xs font-bold text-white/60 uppercase tracking-wider">Real vs Shadow</h3>
            <button onClick={closeCompare} className="text-white/30 hover:text-white/60 transition-colors">
              <X className="w-4 h-4" />
            </button>
          </div>

          {loading ? (
            <div className="text-center text-white/30 text-xs py-4">Loading...</div>
          ) : (
            <>
              <div className="grid grid-cols-2 gap-3">
                {/* Real column */}
                <div className="rounded-lg border border-[#00ff88]/20 bg-[#00ff88]/5 p-3">
                  <div className="flex items-center gap-1.5 mb-2">
                    <ShieldCheck className="w-3.5 h-3.5 text-[#00ff88]" />
                    <span className="text-[10px] font-bold text-[#00ff88] uppercase">Real (Protected)</span>
                  </div>
                  <p className="text-xs font-bold">{String(realProfile?.profile?.name || 'N/A')}</p>
                  <p className="text-lg font-mono font-bold text-[#00ff88]">
                    {Number(realProfile?.balance?.amount || 0).toLocaleString('he-IL', { style: 'currency', currency: 'ILS' })}
                  </p>
                  <p className="text-[10px] text-white/40 mt-1">
                    {(realProfile?.transactions as unknown[] || []).length} transactions
                  </p>
                </div>

                {/* Shadow column */}
                <div className="rounded-lg border border-[#ff3366]/20 bg-[#ff3366]/5 p-3">
                  <div className="flex items-center gap-1.5 mb-2">
                    <ShieldAlert className="w-3.5 h-3.5 text-[#ff3366]" />
                    <span className="text-[10px] font-bold text-[#ff3366] uppercase">What Attacker Sees</span>
                  </div>
                  <p className="text-xs font-bold">{String(shadowProfile?.profile?.name || 'N/A')}</p>
                  <p className="text-lg font-mono font-bold text-[#ff3366]">
                    {Number(shadowProfile?.balance?.amount || 0).toLocaleString('he-IL', { style: 'currency', currency: 'ILS' })}
                  </p>
                  <p className="text-[10px] text-white/40 mt-1">
                    {(shadowProfile?.transactions as unknown[] || []).length} transactions
                  </p>
                </div>
              </div>

              <p className="text-[10px] text-center text-white/30 italic">
                The attacker believes they accessed real data. They didn't.
              </p>
            </>
          )}
        </div>
      )}
    </div>
  )
}
