import { useEffect, useCallback } from 'react'
import { RotateCcw } from 'lucide-react'
import { Header } from '../components/Header'
import { StatsCards } from '../components/StatsCards'
import { TrafficChart } from '../components/TrafficChart'
import { ActivityFeed } from '../components/ActivityFeed'
import { ShadowSessions } from '../components/ShadowSessions'
import { ThreatSignals } from '../components/ThreatSignals'
import { connectSocket } from '../services/socket'
import { getStats, getLogs, getShadowSessions, resetDashboard } from '../services/api'
import { useDashboardStore } from '../stores/dashboardStore'

export function AdminDashboard() {
  const setStats = useDashboardStore((s) => s.setStats)
  const setLogs = useDashboardStore((s) => s.setLogs)
  const setShadowSessions = useDashboardStore((s) => s.setShadowSessions)

  const fetchAll = useCallback(() => {
    getStats().then(setStats).catch(console.error)
    getLogs().then(setLogs).catch(console.error)
    getShadowSessions().then(setShadowSessions).catch(console.error)
  }, [setStats, setLogs, setShadowSessions])

  useEffect(() => {
    const cleanup = connectSocket()
    fetchAll()

    // Poll every 5s as fallback
    const interval = setInterval(() => {
      getStats().then(setStats).catch(console.error)
      getShadowSessions().then(setShadowSessions).catch(console.error)
    }, 5000)

    return () => {
      cleanup()
      clearInterval(interval)
    }
  }, [setStats, setLogs, setShadowSessions, fetchAll])

  const handleReset = async () => {
    if (!window.confirm('Reset all dashboard data? This cannot be undone.')) return
    await resetDashboard()
    fetchAll()
  }

  return (
    <div className="min-h-screen bg-[#050510]">
      <Header />
      <main className="max-w-7xl mx-auto px-4 py-6 space-y-6">
        <div className="flex items-center justify-between">
          <h1 className="text-sm font-bold tracking-tight text-white/60 uppercase">Dashboard</h1>
          <button
            onClick={handleReset}
            className="flex items-center gap-1.5 text-[10px] font-bold px-3 py-1.5 rounded-lg border border-[#ff3366]/30 text-[#ff3366] hover:bg-[#ff3366]/10 transition-colors"
          >
            <RotateCcw className="w-3 h-3" />
            Reset
          </button>
        </div>
        <StatsCards />
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 space-y-6">
            <TrafficChart />
            <ActivityFeed />
          </div>
          <div className="space-y-6">
            <ShadowSessions />
            <ThreatSignals />
          </div>
        </div>
      </main>
      <footer className="max-w-7xl mx-auto px-4 py-8 text-center">
        <p className="text-xs text-white/20 font-mono">ShadowSecurity v1.0 — The Radware Hack 2025</p>
      </footer>
    </div>
  )
}
