import api from '../services/api'
import { useState, useEffect } from 'react'
import { motion } from 'framer-motion'
import { GitBranch, ShieldCheck, Globe, Loader2, ArrowRight, Search, Filter } from 'lucide-react'
import { Link } from 'react-router-dom'

const CorrelatedThreats = () => {
  const [threats, setThreats] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    fetchThreats()
  }, [])

  const fetchThreats = async () => {
    try {
      const rows = await api.getThreats()
      setThreats(rows.map((t, i) => ({ ...t, id: i, pattern: 'Threshold match', events: t.event_count ?? '—', confidence: null, status: 'Unverified', statusColor: 'text-amber-600 bg-amber-100' })))
      setError(null)
    } catch (err) { setThreats([]); setError(err.message) }
    finally { setLoading(false) }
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
          <h1 className="text-3xl font-bold text-dark-900">Correlated Threats</h1>
          <p className="text-dark-500 mt-1">Threshold matches exported by the correlation script, not verified blocks</p>
        </div>
        <div className="flex items-center gap-3">
          <button className="btn-secondary flex items-center gap-2"><Filter className="w-4 h-4" /> Filters</button>
          <button className="btn-primary flex items-center gap-2">Export Report</button>
        </div>
      </div>

      <div className="glass-card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead className="bg-beige-50">
              <tr>
                <th className="px-6 py-4 text-left text-xs font-medium text-dark-500 uppercase tracking-wider">Threat IP</th>
                <th className="px-6 py-4 text-left text-xs font-medium text-dark-500 uppercase tracking-wider">Cloud</th>
                <th className="px-6 py-4 text-left text-xs font-medium text-dark-500 uppercase tracking-wider">Attack Pattern</th>
                <th className="px-6 py-4 text-left text-xs font-medium text-dark-500 uppercase tracking-wider">Confidence</th>
                <th className="px-6 py-4 text-left text-xs font-medium text-dark-500 uppercase tracking-wider">Events</th>
                <th className="px-6 py-4 text-left text-xs font-medium text-dark-500 uppercase tracking-wider">Detected</th>
                <th className="px-6 py-4 text-left text-xs font-medium text-dark-500 uppercase tracking-wider">Status</th>
                <th className="px-6 py-4 text-left text-xs font-medium text-dark-500 uppercase tracking-wider">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-beige-200">
              {threats.map((threat, index) => (
                <motion.tr
                  key={threat.id}
                  initial={{ opacity: 0, x: -20 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: index * 0.05 }}
                  className="hover:bg-beige-50"
                >
                  <td className="px-6 py-4"><code className="font-mono text-sm text-dark-900">{threat.ip}</code></td>
                  <td className="px-6 py-4">
                    <span className="px-2 py-1 bg-beige-100 rounded text-xs font-medium text-dark-700">{threat.cloud}</span>
                  </td>
                  <td className="px-6 py-4 text-dark-600">{threat.pattern}</td>
                  <td className="px-6 py-4">
                    Not assessed
                  </td>
                  <td className="px-6 py-4 text-sm font-medium text-dark-900">{threat.events}</td>
                  <td className="px-6 py-4 text-sm text-dark-500">{threat.timestamp || 'Unknown'}</td>
                  <td className="px-6 py-4">
                    <span className={`px-2.5 py-1 rounded-full text-xs font-medium border ${threat.statusColor}`}>
                      {threat.status}
                    </span>
                  </td>
                  <td className="px-6 py-4">
                    <Link to="/blocked-ips" className="btn-ghost text-sm flex items-center gap-1">
                      View Details <ArrowRight className="w-3.5 h-3.5" />
                    </Link>
                  </td>
                </motion.tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </motion.div>
  )
}

export default CorrelatedThreats
