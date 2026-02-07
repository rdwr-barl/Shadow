import { create } from 'zustand'

export interface Stats {
  total_requests: number
  legit_requests: number
  shadow_requests: number
  attacks_diverted: number
  challenge_requests?: number
  by_stage?: { real: number; monitor: number; challenge: number; shadow: number }
}

export interface Signal {
  type: string
  detail: string
  tier?: 'passive' | 'active' | 'definitive'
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
  stage?: 'real' | 'monitor' | 'challenge' | 'shadow'
}

export interface SessionDetail {
  session_id: string
  score: number
  stage: 'real' | 'monitor' | 'challenge' | 'shadow'
  signals: Signal[]
  page_loaded: boolean
  api_calls: { path: string; time: string }[]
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
  sessionDetail: SessionDetail | null
  isConnected: boolean
  setStats: (s: Stats) => void
  addLog: (l: LogEntry) => void
  setLogs: (l: LogEntry[]) => void
  setShadowSessions: (s: ShadowSession[]) => void
  setSessionDetail: (d: SessionDetail | null) => void
  setConnected: (c: boolean) => void
}

export const useDashboardStore = create<DashboardState>((set) => ({
  stats: { total_requests: 0, legit_requests: 0, shadow_requests: 0, attacks_diverted: 0 },
  logs: [],
  shadowSessions: [],
  sessionDetail: null,
  isConnected: false,
  setStats: (stats) => set({ stats }),
  addLog: (log) =>
    set((state) => ({
      logs: [log, ...state.logs].slice(0, 50),
    })),
  setLogs: (logs) => set({ logs: logs.slice(0, 50) }),
  setShadowSessions: (shadowSessions) => set({ shadowSessions }),
  setSessionDetail: (sessionDetail) => set({ sessionDetail }),
  setConnected: (isConnected) => set({ isConnected }),
}))
