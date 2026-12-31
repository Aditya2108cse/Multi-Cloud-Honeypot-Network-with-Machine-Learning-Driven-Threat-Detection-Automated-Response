import api, { setMode as setApiMode, getMode, streamEvents } from '../services/api'
import { useState, useEffect } from 'react'
import {displayMode} from './Operations'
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
  const [scenario,setScenario]=useState('mixed')
  const [running,setRunning]=useState(false)
  const [feedback,setFeedback] = useState('')
  const isOperator = user.role === 'admin' || user.role === 'analyst'
  function changeMode(value) {
    setRunning(false);setApiMode(value); setMode(value); setFeedback('')
  }
  async function action(kind) {
    setBusy(true);setFeedback('')
    try {
      const result = kind === 'generate' ? await api.generate(80,scenario) : kind === 'reset' ? await api.resetSimulation() : await api.importLocal()
      setFeedback(kind === 'reset' ? result.removed + ' simulated events removed' : result.inserted + ' events stored')
      window.dispatchEvent(new Event('sentinel-events-updated'))
    } catch(err) {setFeedback(err.message)}
    finally {setBusy(false)}
  }
  useEffect(()=>{
    if(!running || mode!=='simulation' || !isOperator)return
    let stopped=false,timer, batches=0
    async function tick(){
      if(stopped||getMode()!=='simulation')return
      try{
        const result=await api.generate(24,scenario)
        if(stopped)return
        batches+=1
        setFeedback('Exercise batch '+batches+'/8 · '+result.inserted+' observations stored')
        window.dispatchEvent(new Event('sentinel-events-updated'))
        if(batches>=8){setRunning(false);return}
        timer=setTimeout(tick,8000)
      }catch(err){if(!stopped){setFeedback(err.message);setRunning(false)}}
    }
    tick()
    return ()=>{stopped=true;clearTimeout(timer)}
  },[running,mode,scenario,isOperator])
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
      if (!controller.signal.aborted) timer = setTimeout(connect, import.meta.env.VITE_HOSTED === '1' ? 15000 : 2000)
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
    { path: '/blocked-ips', label: 'Response status', icon: ShieldOff },
    { path: '/geo-map', label: 'Global Intelligence', icon: Globe },
    { path: '/reports', label: 'Reports', icon: FileText },
    { path: '/whitelist', label: 'Trusted network notes', icon: Users },
    { path: '/settings', label: 'Settings', icon: Settings },
    ...(user.role === 'admin' ? [{ path: '/system-logs', label: 'Audit trail', icon: Terminal }] : []),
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
          <div className="sentinel-workspace glass-card">
            <div className="workspace-controls">
              <label className="flex gap-2 items-center text-sm">Workspace<select disabled={busy} value={mode} onChange={e=>changeMode(e.target.value)} className="border rounded-lg p-2"><option value="simulation">Exercise (synthetic)</option><option value="local">Local monitoring</option><option value="cloud">Cloud monitoring</option></select></label>
              <span className="mode-pill" data-mode={mode}>{mode==='simulation'?'Exercise · synthetic data':displayMode(mode)}</span>
              <span className="text-xs text-dark-500"><span className={"sentinel-status-dot "+(streamStatus==="Connected"?"online":"")}/> Stream {streamStatus.toLowerCase()}</span>
            </div>
            <div className="workspace-controls">
              {mode==='simulation'&&isOperator&&<><select aria-label="Exercise scenario" value={scenario} disabled={busy||running} onChange={e=>setScenario(e.target.value)}><option value="mixed">Mixed activity</option><option value="credential">Repeated login attempts</option><option value="recon">Service discovery</option><option value="distributed">Cross-provider activity</option></select><button disabled={busy||running} className="btn-primary" onClick={()=>action('generate')}>Generate events</button><button disabled={busy} className="btn-secondary" onClick={()=>setRunning(!running)}>{running?'Stop exercise':'Start exercise'}</button></>}
              {mode==='simulation' && user.role==='admin' && <button disabled={busy||running} className="btn-secondary" onClick={()=>{if(confirm('Delete only simulated events?'))action('reset')}}>Reset</button>}
              {mode==='local' && isOperator && <button disabled={busy} className="btn-primary" onClick={()=>action('import')}>Import local log</button>}
            </div>
            {feedback&&<p role="status" className="text-xs text-dark-500 w-full">{feedback}</p>}
          </div>
          <AnimatePresence mode="wait">
            <div key={location.pathname + ':' + mode}>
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
