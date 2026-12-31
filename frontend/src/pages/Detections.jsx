import { useState } from 'react'
import {useSearchParams,Link} from 'react-router-dom'
import {Heading,Chip,Empty,timeText} from '../components/Operations'
import { useApiData } from '../hooks/useApi'
import api from '../services/api'

export default function Detections() {
  const [params,setParams]=useSearchParams()
  const ip=params.get('ip')||''
  const [minutes, setMinutes] = useState(15)
  const [severity,setSeverity] = useState('all')
  const {data,loading,error,refetch} = useApiData(()=>api.getDetections(minutes),[minutes])
  const findings = (data?.findings || []).filter(f=>(severity==='all'||f.severity===severity)&&(!ip||f.ip===ip))
  return <section className="soc-page">
    <Heading title="Behavioral detections" description="Explainable indicators and learned baseline. Risk scores are not probabilities of compromise."/>
    <div className="glass-card p-4 flex flex-wrap gap-4 items-center">
      <label>Window <select value={minutes} onChange={e=>setMinutes(Number(e.target.value))}><option value={5}>5 min</option><option value={15}>15 min</option><option value={60}>60 min</option></select></label>
      <label>Severity <select value={severity} onChange={e=>setSeverity(e.target.value)}><option value="all">All</option><option value="high">High</option><option value="medium">Medium</option><option value="low">Low</option></select></label>
      <button className="btn-secondary" onClick={refetch}>Refresh</button>{ip&&<button className="btn-secondary" onClick={()=>setParams({})}>Clear source filter: {ip}</button>}
    </div>
    {error && <p role="alert">{error}</p>}
    {loading && <p role="status">Analyzing stored events…</p>}
    {!loading && !error && data && <>
      <div className="glass-card p-4"><strong>{data.total_findings} flagged sources</strong><p>Baseline: {data.baseline.status} ({data.baseline.sample_count} historical observations). {data.truncated && '50,000 event analysis cap reached; baseline disabled.'}</p><p className="text-sm">Updated {new Date(data.as_of).toLocaleString()}</p></div>
      {!findings.length && <p>No matching behavioral findings in this window.</p>}
      {findings.map(f=><article key={f.ip} className="glass-card p-5 space-y-2"><div className="flex flex-wrap justify-between gap-2"><code>{f.ip}</code><span><Chip value={f.severity}/> · {f.score}/100</span></div><p>{f.events} events · {f.providers.join(', ')} · {f.services.join(', ')||'unknown service'}</p><ul className="list-disc pl-5">{f.reasons.map(r=><li key={r}>{r}</li>)}</ul><div className="flex flex-wrap items-center justify-between gap-2"><span className="muted">Last seen {timeText(f.last_seen)}</span><Link to={'/incidents?ip='+encodeURIComponent(f.ip)} className="btn-secondary text-sm">Open review</Link></div></article>)}
    </>}
  </section>
}
