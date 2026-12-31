import api, { setMode as setApiMode, getMode, streamEvents } from '../services/api'
import { useState, useEffect } from 'react'
import { Outlet, NavLink, useLocation } from 'react-router-dom'
import { motion, AnimatePresence } from 'framer-motion'
import {
  Shield,
  Bell,
  Search,
  ChevronDown,
  Menu,
  X,
  ShieldCheck,
  Zap,
  Home,
  AlertTriangle,
  GitBranch,
  ShieldOff,
  Globe,
  FileText,
  Users,
  Settings,
  Terminal,
  Sun,
  Moon,
  Loader2,
} from 'lucide-react'
import Sidebar from './Sidebar'
import Header from './Header'
import AIAssistant from './AIAssistant'

const Layout = ({user, onLogout}) => {
  const [mode, setMode] = useState(getMode())
  const [streamStatus, setStreamStatus] = useState('Connecting')
  const [busy, setBusy] = useState(false)
  const [feedback,setFeedback] = useState('')
  const isOperator = user.role === 'admin' || user.role === 'analyst'
  function changeMode(value) {
    setApiMode(value); setMode(value); setFeedback('')
  }
  async function action(kind) {
    setBusy(true);setFeedback('')
    try {
      const result = kind === 'generate' ? await api.generate() : kind === 'reset' ? await api.resetSimulation() : await api.importLocal()
      setFeedback(kind === 'reset' ? result.removed + ' simulated events removed' : result.inserted + ' events stored')
      window.dispatchEvent(new Event('sentinel-events-updated'))
    } catch(err) {setFeedback(err.message)}
    finally {setBusy(false)}
  }
  useEffect(() => {
    const controller = new AbortController()
    let timer, last = null
    async function connect() {
      try {
        await streamEvents(mode, controller.signal, (snapshot) => {
          setStreamStatus('Connected')
          if (last !== snapshot.count) {
            last = snapshot.count
            window.dispatchEvent(new Event('sentinel-events-updated'))
          }
        })
      } catch { if (!controller.signal.aborted) setStreamStatus('Reconnecting') }
      if (!controller.signal.aborted) timer = setTimeout(connect, 2000)
    }
    setStreamStatus('Connecting');connect()
    return ()=>{controller.abort();clearTimeout(timer)}
  },[mode])
  const [sidebarOpen, setSidebarOpen] = useState(true)
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false)
  const [systemStatus, setSystemStatus] = useState({ status: 'checking', message: 'Checking...' })
  const location = useLocation()

  useEffect(() => {
    // Fetch system status
    api.getSystemStatus()
      .then(data => setSystemStatus(data))
      .catch(() => setSystemStatus({ status: 'degraded', message: 'Backend unavailable' }))
  }, [mode])

  const navItems = [
    { path: '/', label: 'Dashboard', icon: Home },
    { path: '/incidents', label: 'Incident Review', icon: ShieldCheck },
    { path: '/detections', label: 'Detections', icon: Zap },
    { path: '/alerts', label: 'Alerts', icon: AlertTriangle },
    { path: '/correlated-threats', label: 'Correlated Threats', icon: GitBranch },
    { path: '/blocked-ips', label: 'Blocked IPs', icon: ShieldOff },
    { path: '/geo-map', label: 'Global Intelligence', icon: Globe },
    { path: '/reports', label: 'Reports', icon: FileText },
    { path: '/whitelist', label: 'Whitelist', icon: Users },
    { path: '/settings', label: 'Settings', icon: Settings },
    { path: '/system-logs', label: 'System Logs', icon: Terminal },
    ...(user.role === 'admin' ? [{ path: '/sensors', label: 'Sensors', icon: Globe }] : []),
  ]

  return (
    <div className="min-h-screen bg-beige-50 transition-all duration-300">
      {/* Mobile sidebar overlay */}
      <AnimatePresence>
        {mobileSidebarOpen && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 bg-black/30 z-40 lg:hidden"
            onClick={() => setMobileSidebarOpen(false)}
          />
        )}
      </AnimatePresence>

      {/* Sidebar */}
      <Sidebar
        isOpen={sidebarOpen}
        mobileOpen={mobileSidebarOpen}
        onMobileClose={() => setMobileSidebarOpen(false)}
        onExpand={() => setSidebarOpen(true)}
        navItems={navItems}
        systemStatus={systemStatus}
        location={location}
      />

      {/* Main content */}
      <div className={`transition-all duration-300 ${sidebarOpen ? 'lg:pl-64' : 'lg:pl-20'}`}>
        {/* Header */}
        <Header
          onMenuClick={() => setMobileSidebarOpen(true)}
          sidebarOpen={sidebarOpen}
          onToggleSidebar={() => setSidebarOpen(!sidebarOpen)}
          user={user}
          onLogout={onLogout}
          navItems={navItems}
        />

        {/* Page content */}
        <main className="sentinel-main p-3 sm:p-5 lg:p-8 pt-4">
          <div className="sentinel-workspace glass-card p-4 mb-5 space-y-2">
            <div className="flex flex-wrap items-center gap-3">
              <label className="flex gap-2 items-center">Operating mode<select disabled={busy} value={mode} onChange={e=>changeMode(e.target.value)} className="border rounded-lg p-2"><option value="simulation">Simulation (synthetic)</option><option value="local">Local live</option><option value="cloud">Multi-cloud live</option></select></label>
              <span className="text-sm text-dark-500"><span className={"sentinel-status-dot "+(streamStatus==="Connected"?"online":"")}/> Event stream: {streamStatus}</span>
              {mode==='simulation' && isOperator && <button disabled={busy} className="btn-primary" onClick={()=>action('generate')}>Generate demo events</button>}
              {mode==='simulation' && user.role==='admin' && <button disabled={busy} className="btn-secondary" onClick={()=>{if(confirm('Delete only simulated events?'))action('reset')}}>Reset simulation</button>}
              {mode==='local' && isOperator && <button disabled={busy} className="btn-primary" onClick={()=>action('import')}>Import local log</button>}
            </div>
            <p className="text-sm text-dark-500">{mode==='simulation'?'Synthetic events only. No real response.':mode==='local'?'Imported or authenticated local sensor events.':'Authenticated cloud sensor events. No provisioned resources or verified firewall state.'}</p>
            {feedback&&<p role="status" className="text-sm">{feedback}</p>}
          </div>
          <AnimatePresence mode="wait">
            <div key={location.pathname + ':' + mode}>
              {['/reports', '/whitelist', '/settings', '/system-logs'].includes(location.pathname) &&
                <p role="status" className="glass-card p-3 mb-4 text-amber-700">Prototype screen — example data and local-only controls, not live security operations.</p>}
              <Outlet />
            </div>
          </AnimatePresence>
        </main>

        {/* AI Assistant Panel */}
        <AIAssistant key={mode} />
      </div>
    </div>
  )
}

export default Layout
