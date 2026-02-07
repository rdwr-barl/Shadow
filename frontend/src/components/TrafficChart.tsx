import { useMemo } from 'react'
import { AreaChart, Area, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, Legend } from 'recharts'
import { useDashboardStore } from '../stores/dashboardStore'

interface StageBucket {
  real: number
  monitor: number
  challenge: number
  shadow: number
}

export function TrafficChart() {
  const logs = useDashboardStore((s) => s.logs)

  const chartData = useMemo(() => {
    if (logs.length === 0) return []

    const buckets = new Map<string, StageBucket>()

    logs.forEach((log) => {
      try {
        const d = new Date(log.timestamp)
        const seconds = Math.floor(d.getTime() / 10000) * 10
        const key = new Date(seconds * 1000).toLocaleTimeString('en-US', {
          hour12: false,
          hour: '2-digit',
          minute: '2-digit',
          second: '2-digit',
        })

        if (!buckets.has(key)) {
          buckets.set(key, { real: 0, monitor: 0, challenge: 0, shadow: 0 })
        }
        const bucket = buckets.get(key)!
        const stage = log.stage || (log.is_shadow ? 'shadow' : 'real')
        bucket[stage]++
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
            <AreaChart data={chartData}>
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
              <Legend
                iconType="circle"
                iconSize={8}
                wrapperStyle={{ fontSize: 10, color: '#ffffff80' }}
              />
              <Area type="monotone" dataKey="real" stackId="1" stroke="#00ff88" fill="#00ff88" fillOpacity={0.3} name="Real" />
              <Area type="monotone" dataKey="monitor" stackId="1" stroke="#5b6ef1" fill="#5b6ef1" fillOpacity={0.3} name="Monitor" />
              <Area type="monotone" dataKey="challenge" stackId="1" stroke="#ffaa00" fill="#ffaa00" fillOpacity={0.3} name="Challenge" />
              <Area type="monotone" dataKey="shadow" stackId="1" stroke="#ff3366" fill="#ff3366" fillOpacity={0.3} name="Shadow" />
            </AreaChart>
          </ResponsiveContainer>
        )}
      </div>
    </div>
  )
}
