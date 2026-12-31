/**
 * API Service Layer for SafeNet Sentinel Frontend
 * Communicates with the FastAPI backend wrapper
 */

export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/$/, '')

let token = null
let mode = 'simulation'
export function setSession(value) { token = value }
export function setMode(value) { mode = value }
export function getMode() { return mode }

class ApiError extends Error {
  constructor(message, status, data) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.data = data
  }
}

async function request(endpoint, options = {}) {
  const url = `${API_BASE_URL}${endpoint}`
  
  const requestToken = token
  const config = {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      'X-Sentinel-Mode': mode,
      ...(requestToken ? { Authorization: 'Bearer ' + requestToken } : {}),
      ...options.headers,
    },
    signal: options.signal || AbortSignal.timeout(30000),
  }

  if (config.body && typeof config.body === 'object') {
    config.body = JSON.stringify(config.body)
  }

  try {
    const response = await fetch(url, config)
    
    if (!response.ok) {
      const errorData = await response.json().catch(() => ({}))
      if (response.status === 401 && requestToken && requestToken === token) window.dispatchEvent(new Event('sentinel-session-expired'))
      throw new ApiError(
        (typeof errorData.detail === 'string' ? errorData.detail : null) || `HTTP error! status: ${response.status}`,
        response.status,
        errorData
      )
    }
    
    // Handle 204 No Content
    if (response.status === 204) {
      return null
    }
    
    return await response.json()
  } catch (error) {
    if (error instanceof ApiError) {
      throw error
    }
    // Network error or other
    throw new ApiError(
      error.message || 'Network error. Please check if the backend is running.',
      0,
      { originalError: error }
    )
  }
}

// API Methods
export async function streamEvents(activeMode, signal, onSnapshot) {
  const response = await fetch(API_BASE_URL + '/stream' + (import.meta.env.VITE_HOSTED === '1' ? '?once=true' : ''), {
    headers: { Authorization: 'Bearer ' + token, 'X-Sentinel-Mode': activeMode },
    signal,
  })
  if (response.status === 401) { window.dispatchEvent(new Event('sentinel-session-expired')); return }
  if (!response.ok || !response.body) throw new Error('Event stream unavailable')
  const reader = response.body.getReader(), decoder = new TextDecoder()
  let buffer = ''
  try {
    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      const frames = buffer.split('\n\n')
      buffer = frames.pop()
      for (const frame of frames) {
        if (frame.startsWith('data: ')) onSnapshot(JSON.parse(frame.slice(6)))
      }
    }
  } finally { reader.releaseLock() }
}

export const api = {
  register: (username, code, password) => request('/auth/register', {method:'POST',body:{username,code,password}}),
  resetPassword: (username, code, password) => request('/auth/reset-password', {method:'POST',body:{username,code,password}}),
  login: (username, password) => request('/auth/login', { method: 'POST', body: {username, password} }),
  logout: () => request('/auth/logout', { method: 'POST' }),
  generate: (count=80, scenario='mixed') => request('/simulation/generate', {method:'POST',body:{count,scenario}}),
  resetSimulation: () => request('/simulation/reset', {method:'POST'}),
  importLocal: () => request('/events/import-local', {method:'POST'}),
  sensors: () => request('/sensors'),
  enrollSensor: (data) => request('/sensors', {method:'POST',body:data}),
  revokeSensor: (id) => request('/sensors/' + encodeURIComponent(id) + '/revoke', {method:'POST'}),
  getIncidents: () => request('/incidents'),
  proposeIncident: (source_ip,minutes) => request('/incidents',{method:'POST',body:{source_ip,minutes}}),
  transitionIncident: (id,action) => request('/incidents/'+encodeURIComponent(id)+'/transition',{method:'POST',body:{action}}),
  getIntelligence: () => request('/intelligence'),
  getDetections: (minutes=15) => request('/detections?minutes='+minutes),
  getEvents: (limit=100) => request('/events?limit='+limit),
  getOverview: (hours=24) => request('/overview?hours='+hours),
  getReportData: (hours=24) => request('/report-data?hours='+hours),
  getReviewExceptions: () => request('/review-exceptions'),
  addReviewException: (network,note) => request('/review-exceptions',{method:'POST',body:{network,note}}),
  removeReviewException: (id) => request('/review-exceptions/'+encodeURIComponent(id)+'/remove',{method:'POST'}),
  getAudit: () => request('/audit'),
  // Health & Status
  healthCheck: () => request('/health'),
  getSystemStatus: () => request('/system-status'),

  // Threats
  getThreats: () => request('/threats'),
  getThreatStatus: (ip) => request(`/threats/${ip}/status`),
  triggerBlock: () => request('/block', { method: 'POST' }),
  triggerReset: () => request('/reset', { method: 'POST' }),
  triggerCorrelation: () => request('/correlate', { method: 'POST' }),

  // KPI & Dashboard
  getKPI: () => request('/kpi'),
  getChartData: (hours = 24) => request(`/chart-data?hours=${hours}`),
  getRecentAlerts: (limit = 20) => request(`/alerts?limit=${limit}`),
  getTopAttackers: (limit = 10) => request(`/top-attackers?limit=${limit}`),

  // Configuration
  getConfig: () => request('/config'),
  updateConfig: (config) => request('/config', { method: 'PUT', body: config }),
}

export { ApiError }
export default api
