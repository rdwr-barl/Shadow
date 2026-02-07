import { io, Socket } from 'socket.io-client'
import { useDashboardStore } from '../stores/dashboardStore'

let socket: Socket | null = null

export function connectSocket(): () => void {
  const { setStats, addLog, setLogs, setConnected } = useDashboardStore.getState()

  socket = io('/', {
    transports: ['websocket', 'polling'],
  })

  socket.on('connect', () => {
    console.log('[Socket.IO] Connected')
    setConnected(true)
  })

  socket.on('disconnect', () => {
    console.log('[Socket.IO] Disconnected')
    setConnected(false)
  })

  socket.on('stats_update', (data) => {
    setStats(data)
  })

  socket.on('new_request', (data) => {
    addLog(data)
  })

  socket.on('initial_logs', (data) => {
    setLogs(data)
  })

  return () => {
    socket?.disconnect()
    socket = null
  }
}
