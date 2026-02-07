import { create } from 'zustand'

export interface Stats {
  total_requests: number
  legit_requests: number
  shadow_requests: number
  attacks_diverted: number
}

export interface Signal {
  type: string
  detail: string
}

export interface LogEntry {
  id: string
  timestamp: string
  session_id: string
  ip: string
  method: string
  path: string
  is_shadow: boolean
  threat_score: number
  signals: Signal[]
  user_agent: string
}

export interface ShadowSession {
  session_id: string
  name: string
  balance: number
  created_at: string
}

interface DashboardState {
  stats: Stats
  logs: LogEntry[]
  shadowSessions: ShadowSession[]
  isConnected: boolean
  setStats: (s: Stats) => void
  addLog: (l: LogEntry) => void
  setLogs: (l: LogEntry[]) => void
  setShadowSessions: (s: ShadowSession[]) => void
  setConnected: (c: boolean) => void
}

export const useDashboardStore = create<DashboardState>((set) => ({
  stats: { total_requests: 0, legit_requests: 0, shadow_requests: 0, attacks_diverted: 0 },
  logs: [],
  shadowSessions: [],
  isConnected: false,
  setStats: (stats) => set({ stats }),
  addLog: (log) =>
    set((state) => ({
      logs: [log, ...state.logs].slice(0, 50),
    })),
  setLogs: (logs) => set({ logs: logs.slice(0, 50) }),
  setShadowSessions: (shadowSessions) => set({ shadowSessions }),
  setConnected: (isConnected) => set({ isConnected }),
}))
