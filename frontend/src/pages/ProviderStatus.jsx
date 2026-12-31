import api from '../services/api'
import { useState, useEffect } from 'react'
import { motion } from 'framer-motion'
import { ShieldCheck, ShieldOff, CheckCircle, XCircle, Loader2, RefreshCw, Trash2 } from 'lucide-react'

const BlockedIPs = () => {
  const [blockedIPs, setBlockedIPs] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [checking, setChecking] = useState(new Set())

  useEffect(() => {
    fetchBlockedIPs()
  }, [])

  const fetchBlockedIPs = async () => {
    setLoading(true)
    try {
      const threats = await api.getThreats()
      const ips = [...new Set(threats.map(t => t.ip))].slice(0, 10)
      const rows = await Promise.all(ips.map(async ip => {
        const status = await api.getThreatStatus(ip).catch(() => ({aws: 'UNKNOWN', azure: 'UNKNOWN', gcp: 'UNKNOWN'}))
        return {ip, cloud: threats.find(t => t.ip === ip)?.cloud || 'Unknown', ...status, blockedAt: null}
      }))
      setBlockedIPs(rows)
      setError(null)
    } catch (err) { setBlockedIPs([]); setError(err.message) }
    finally { setLoading(false) }
  }

  const checkStatus = async (ip) => {
    setChecking(prev => new Set(prev).add(ip))
    try {
      const status = await api.getThreatStatus(ip)
      setBlockedIPs(prev => prev.map(item => item.ip === ip ? {...item, ...status} : item))
    } catch (err) {
      setError(err.message)
      setBlockedIPs(prev => prev.map(item => item.ip === ip ? {...item, aws: 'UNKNOWN', azure: 'UNKNOWN', gcp: 'UNKNOWN'} : item))
    } finally { setChecking(prev => { const next = new Set(prev); next.delete(ip); return next }) }
  }

  const getStatusIcon = (status) => {
    if (status === 'BLOCKED') return <CheckCircle className="w-5 h-5 text-primary-600" />
    if (status === 'NOT_BLOCKED') return <XCircle className="w-5 h-5 text-red-500" />
    return <ShieldOff className="w-5 h-5 text-dark-400" />
  }

  if (loading) {
    return <div className="flex items-center justify-center h-64"><Loader2 className="w-10 h-10 text-primary-500 animate-spin" /></div>
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4 }}
      className="space-y-6"
    >
      {error && <p role="alert" className="glass-card p-4 text-amber-700">{error}</p>}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold text-dark-900">Blocked IPs</h1>
          <p className="text-dark-500 mt-1">Provider checks for up to 10 exported IPs; not proof of end-to-end enforcement</p>
        </div>
        <div className="flex items-center gap-3">
          <button onClick={fetchBlockedIPs} disabled={loading} className="btn-secondary flex items-center gap-2">
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        </div>
      </div>

      <div className="glass-card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead className="bg-beige-50">
              <tr>
                <th className="px-6 py-4 text-left text-xs font-medium text-dark-500 uppercase tracking-wider">IP Address</th>
                <th className="px-6 py-4 text-left text-xs font-medium text-dark-500 uppercase tracking-wider">Origin Cloud</th>
                <th className="px-6 py-4 text-left text-xs font-medium text-dark-500 uppercase tracking-wider">AWS</th>
                <th className="px-6 py-4 text-left text-xs font-medium text-dark-500 uppercase tracking-wider">Azure</th>
                <th className="px-6 py-4 text-left text-xs font-medium text-dark-500 uppercase tracking-wider">GCP</th>
                <th className="px-6 py-4 text-left text-xs font-medium text-dark-500 uppercase tracking-wider">Blocked At</th>
                <th className="px-6 py-4 text-left text-xs font-medium text-dark-500 uppercase tracking-wider">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-beige-200">
              {blockedIPs.map((item, index) => (
                <motion.tr
                  key={item.ip}
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: index * 0.05 }}
                  className="hover:bg-beige-50"
                >
                  <td className="px-6 py-4"><code className="font-mono text-sm text-dark-900">{item.ip}</code></td>
                  <td className="px-6 py-4">
                    <span className="px-2 py-1 bg-beige-100 rounded text-xs font-medium text-dark-700">{item.cloud}</span>
                  </td>
                  <td className="px-6 py-4">
                    <div className="flex items-center gap-2">
                      {getStatusIcon(item.aws)}
                      <span className={`text-sm ${item.aws === 'BLOCKED' ? 'text-primary-600' : item.aws === 'NOT_BLOCKED' ? 'text-red-600' : 'text-dark-400'}`}>
                        {item.aws}
                      </span>
                    </div>
                  </td>
                  <td className="px-6 py-4">
                    <div className="flex items-center gap-2">
                      {getStatusIcon(item.azure)}
                      <span className={`text-sm ${item.azure === 'BLOCKED' ? 'text-primary-600' : item.azure === 'NOT_BLOCKED' ? 'text-red-600' : 'text-dark-400'}`}>
                        {item.azure}
                      </span>
                    </div>
                  </td>
                  <td className="px-6 py-4">
                    <div className="flex items-center gap-2">
                      {getStatusIcon(item.gcp)}
                      <span className={`text-sm ${item.gcp === 'BLOCKED' ? 'text-primary-600' : item.gcp === 'NOT_BLOCKED' ? 'text-red-600' : 'text-dark-400'}`}>
                        {item.gcp}
                      </span>
                    </div>
                  </td>
                  <td className="px-6 py-4 text-sm text-dark-500">Unknown</td>
                  <td className="px-6 py-4">
                    <div className="flex items-center gap-2">
                      <button
                        onClick={() => checkStatus(item.ip)}
                        disabled={checking.has(item.ip)}
                        className="btn-ghost p-2 text-sm"
                        title="Re-check status"
                      >
                        {checking.has(item.ip) ? <RefreshCw className="w-4 h-4 animate-spin" /> : <RefreshCw className="w-4 h-4" />}
                      </button>

                    </div>
                  </td>
                </motion.tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Summary */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.2 }}
          className="glass-card p-6 text-center"
        >
          <div className="text-3xl font-bold text-primary-600">{blockedIPs.filter(i => i.aws === 'BLOCKED').length}</div>
          <div className="text-sm text-dark-500 mt-1">Blocked on AWS</div>
        </motion.div>
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.25 }}
          className="glass-card p-6 text-center"
        >
          <div className="text-3xl font-bold text-primary-600">{blockedIPs.filter(i => i.azure === 'BLOCKED').length}</div>
          <div className="text-sm text-dark-500 mt-1">Blocked on Azure</div>
        </motion.div>
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.3 }}
          className="glass-card p-6 text-center"
        >
          <div className="text-3xl font-bold text-primary-600">{blockedIPs.filter(i => i.gcp === 'BLOCKED').length}</div>
          <div className="text-sm text-dark-500 mt-1">Blocked on GCP</div>
        </motion.div>
      </div>
    </motion.div>
  )
}

export default BlockedIPs
