import { useMemo } from 'react'
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from 'recharts'
import { useDashboardStore } from '../stores/dashboardStore'

export function TrafficChart() {
  const logs = useDashboardStore((s) => s.logs)

  const chartData = useMemo(() => {
    if (logs.length === 0) return []

    const buckets = new Map<string, { legit: number; shadow: number }>()

    logs.forEach((log) => {
      try {
        const d = new Date(log.timestamp)
        const seconds = Math.floor(d.getTime() / 10000) * 10
        const key = new Date(seconds * 1000).toLocaleTimeString('en-US', {
          hour12: false,
          minute: '2-digit',
          second: '2-digit',
        })

        if (!buckets.has(key)) {
          buckets.set(key, { legit: 0, shadow: 0 })
        }
        const bucket = buckets.get(key)!
        if (log.is_shadow) {
          bucket.shadow++
        } else {
          bucket.legit++
        }
      } catch {
        // skip malformed timestamps
      }
    })

    return Array.from(buckets.entries())
      .map(([time, counts]) => ({ time, ...counts }))
      .reverse()
      .slice(-12)
  }, [logs])

  return (
    <div className="rounded-xl border border-white/5 bg-[#0a0a1a] p-5">
      <h2 className="text-sm font-bold tracking-tight mb-4">Traffic Analysis</h2>
      <div className="h-[200px]">
        {chartData.length === 0 ? (
          <div className="h-full flex items-center justify-center text-white/30 text-sm">
            No traffic data yet
          </div>
        ) : (
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData} barGap={2}>
              <CartesianGrid strokeDasharray="3 3" stroke="#ffffff08" />
              <XAxis dataKey="time" tick={{ fill: '#ffffff40', fontSize: 10 }} axisLine={{ stroke: '#ffffff10' }} />
              <YAxis tick={{ fill: '#ffffff40', fontSize: 10 }} axisLine={{ stroke: '#ffffff10' }} allowDecimals={false} />
              <Tooltip
                contentStyle={{
                  backgroundColor: '#0a0a1a',
                  border: '1px solid rgba(255,255,255,0.1)',
                  borderRadius: '8px',
                  color: '#fff',
                  fontSize: 12,
                }}
              />
              <Bar dataKey="legit" fill="#00ff88" radius={[3, 3, 0, 0]} name="Legitimate" />
              <Bar dataKey="shadow" fill="#ff3366" radius={[3, 3, 0, 0]} name="Shadow" />
            </BarChart>
          </ResponsiveContainer>
        )}
      </div>
    </div>
  )
}
