import { useEffect } from 'react'
import { Header } from '../components/Header'
import { StatsCards } from '../components/StatsCards'
import { TrafficChart } from '../components/TrafficChart'
import { ActivityFeed } from '../components/ActivityFeed'
import { ShadowSessions } from '../components/ShadowSessions'
import { ThreatSignals } from '../components/ThreatSignals'
import { connectSocket } from '../services/socket'
import { getStats, getLogs, getShadowSessions } from '../services/api'
import { useDashboardStore } from '../stores/dashboardStore'

export function AdminDashboard() {
  const setStats = useDashboardStore((s) => s.setStats)
  const setLogs = useDashboardStore((s) => s.setLogs)
  const setShadowSessions = useDashboardStore((s) => s.setShadowSessions)

  useEffect(() => {
    const cleanup = connectSocket()

    // Initial data fetch
    getStats().then(setStats).catch(console.error)
    getLogs().then(setLogs).catch(console.error)
    getShadowSessions().then(setShadowSessions).catch(console.error)

    // Poll every 5s as fallback
    const interval = setInterval(() => {
      getStats().then(setStats).catch(console.error)
      getShadowSessions().then(setShadowSessions).catch(console.error)
    }, 5000)

    return () => {
      cleanup()
      clearInterval(interval)
    }
  }, [setStats, setLogs, setShadowSessions])

  return (
    <div className="min-h-screen bg-[#050510]">
      <Header />
      <main className="max-w-7xl mx-auto px-4 py-6 space-y-6">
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
