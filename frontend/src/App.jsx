import { useEffect, useState, lazy, Suspense } from 'react'
import api, { setSession, setMode } from './services/api'
import Login from './pages/Login'
const Sensors = lazy(() => import('./pages/Sensors'))
const Detections = lazy(() => import('./pages/Detections'))
const Incidents = lazy(() => import('./pages/Incidents'))
import { BrowserRouter, Routes, Route } from 'react-router-dom'
import { AnimatePresence } from 'framer-motion'
import Layout from './components/Layout'
const Dashboard = lazy(() => import('./pages/Dashboard'))
const Alerts = lazy(() => import('./pages/Alerts'))
const CorrelatedThreats = lazy(() => import('./pages/CorrelatedThreats'))
const BlockedIPs = lazy(() => import('./pages/BlockedIPs'))
const GeoMap = lazy(() => import('./pages/GeoMap'))
const Reports = lazy(() => import('./pages/Reports'))
const Whitelist = lazy(() => import('./pages/Whitelist'))
const Settings = lazy(() => import('./pages/Settings'))
const SystemLogs = lazy(() => import('./pages/SystemLogs'))
import './App.css'

function App() {
  const [user, setUser] = useState(null)
  useEffect(() => {
    const expire = () => { setSession(null); setUser(null) }
    window.addEventListener('sentinel-session-expired', expire)
    return () => window.removeEventListener('sentinel-session-expired', expire)
  }, [])
  const onLogin = (result) => { setSession(result.access_token); setMode('simulation'); setUser(result.user) }
  const onLogout = async () => {
    try { await api.logout() }
    catch { /* Local sign-out still succeeds; server session will expire. */ }
    finally { setSession(null); setUser(null) }
  }
  if (!user) return <Login onLogin={onLogin} />
  return (
    <BrowserRouter>
      <AnimatePresence mode="wait">
        <Suspense fallback={<p role="status" className="p-6">Loading workspace…</p>}><Routes>
          <Route path="/" element={<Layout user={user} onLogout={onLogout} />}>
            <Route index element={<Dashboard />} />
            <Route path="incidents" element={<Incidents user={user} />} />
            <Route path="detections" element={<Detections />} />
            <Route path="alerts" element={<Alerts />} />
            <Route path="correlated-threats" element={<CorrelatedThreats />} />
            <Route path="blocked-ips" element={<BlockedIPs />} />
            <Route path="geo-map" element={<GeoMap />} />
            <Route path="reports" element={<Reports />} />
            <Route path="whitelist" element={<Whitelist user={user} />} />
            <Route path="settings" element={<Settings user={user} />} />
            <Route path="system-logs" element={<SystemLogs user={user} />} />
            <Route path="sensors" element={user.role === "admin" ? <Sensors /> : <p>Administrator access required.</p>} />
          </Route>
        </Routes></Suspense>
      </AnimatePresence>
    </BrowserRouter>
  )
}

export default App

