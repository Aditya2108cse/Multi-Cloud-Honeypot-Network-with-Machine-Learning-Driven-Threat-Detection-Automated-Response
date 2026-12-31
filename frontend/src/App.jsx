import { useEffect, useState } from 'react'
import api, { setSession, setMode } from './services/api'
import Login from './pages/Login'
import Sensors from './pages/Sensors'
import Detections from './pages/Detections'
import Incidents from './pages/Incidents'
import { BrowserRouter, Routes, Route } from 'react-router-dom'
import { AnimatePresence } from 'framer-motion'
import Layout from './components/Layout'
import Dashboard from './pages/Dashboard'
import Alerts from './pages/Alerts'
import CorrelatedThreats from './pages/CorrelatedThreats'
import BlockedIPs from './pages/BlockedIPs'
import GeoMap from './pages/GeoMap'
import Reports from './pages/Reports'
import Whitelist from './pages/Whitelist'
import Settings from './pages/Settings'
import SystemLogs from './pages/SystemLogs'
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
        <Routes>
          <Route path="/" element={<Layout user={user} onLogout={onLogout} />}>
            <Route index element={<Dashboard />} />
            <Route path="incidents" element={<Incidents user={user} />} />
            <Route path="detections" element={<Detections />} />
            <Route path="alerts" element={<Alerts />} />
            <Route path="correlated-threats" element={<CorrelatedThreats />} />
            <Route path="blocked-ips" element={<BlockedIPs />} />
            <Route path="geo-map" element={<GeoMap />} />
            <Route path="reports" element={<Reports />} />
            <Route path="whitelist" element={<Whitelist />} />
            <Route path="settings" element={<Settings />} />
            <Route path="system-logs" element={<SystemLogs />} />
            <Route path="sensors" element={user.role === "admin" ? <Sensors /> : <p>Administrator access required.</p>} />
          </Route>
        </Routes>
      </AnimatePresence>
    </BrowserRouter>
  )
}

export default App

