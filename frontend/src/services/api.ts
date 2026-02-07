import type { Stats, LogEntry, ShadowSession, SessionDetail } from '../stores/dashboardStore'

const BASE = ''

export async function getStats(): Promise<Stats> {
  const res = await fetch(`${BASE}/api/dashboard/stats`)
  return res.json()
}

export async function getLogs(limit = 50): Promise<LogEntry[]> {
  const res = await fetch(`${BASE}/api/dashboard/logs?limit=${limit}`)
  return res.json()
}

export async function getShadowSessions(): Promise<ShadowSession[]> {
  const res = await fetch(`${BASE}/api/dashboard/shadow-sessions`)
  return res.json()
}

export async function getCompare(sessionId: string): Promise<{ real: Record<string, unknown>; shadow: Record<string, unknown> }> {
  const res = await fetch(`${BASE}/api/dashboard/compare/${sessionId}`)
  return res.json()
}

export async function getSessionDetail(sessionId: string): Promise<SessionDetail> {
  const res = await fetch(`${BASE}/api/dashboard/session-detail/${sessionId}`)
  return res.json()
}

export async function resetDashboard(): Promise<void> {
  await fetch(`${BASE}/api/dashboard/reset`, { method: 'POST' })
}
