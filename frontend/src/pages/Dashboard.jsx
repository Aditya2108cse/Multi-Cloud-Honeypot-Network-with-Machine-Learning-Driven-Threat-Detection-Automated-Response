import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Activity, Users, ShieldAlert, ClipboardCheck, RefreshCw, ArrowRight } from 'lucide-react'
import { AreaChart,Area,CartesianGrid,XAxis,YAxis,Tooltip,ResponsiveContainer } from 'recharts'
import { useApiData } from '../hooks/useApi'
import api from '../services/api'
import { Heading,Metric,Chip,Bars,Empty,timeText,displayMode } from '../components/Operations'

export default function Dashboard(){
  const [hours,setHours]=useState(24)
  const {data:d,loading,error,refetch}=useApiData(()=>api.getOverview(hours),[hours])
  const incidentCount=Object.values(d?.incident_counts||{}).reduce((a,b)=>a+b,0)
  return <section className="soc-page">
    <Heading title="Security overview" description="Monitor sensor observations, behavioral evidence and incident review from one workspace."><select aria-label="Observation range" value={hours} onChange={e=>setHours(+e.target.value)}><option value={1}>Last hour</option><option value={6}>Last 6 hours</option><option value={24}>Last 24 hours</option><option value={168}>Last 7 days</option></select><button className="btn-secondary" onClick={refetch}><RefreshCw size={15}/><span className="sr-only">Refresh</span></button></Heading>
    {error&&<p role="alert" className="glass-card p-3">{error}</p>}
    {loading&&!d&&<p role="status">Loading telemetry…</p>}
    {d&&<><div className="soc-metrics">
      <Metric icon={Activity} label="Observed events" value={d.events.toLocaleString()} detail={displayMode(d.mode)+' · selected period'}/>
      <Metric icon={Users} label="Unique sources" value={d.sources.toLocaleString()} detail="Distinct observed IP addresses"/>
      <Metric icon={ShieldAlert} label="Flagged sources" value={d.findings} detail={(d.severity.high||0)+' high risk · last 15 min'}/>
      <Metric icon={ClipboardCheck} label="Review plans" value={incidentCount} detail={(d.incident_counts.pending||0)+' awaiting review · all time'}/>
    </div>
    <div className="soc-columns">
      <article className="glass-card soc-card"><div className="flex items-center justify-between gap-2"><div><h2>Observed activity</h2><p className="muted">Hourly event volume · local time</p></div><Chip value={d.mode==='simulation'?'Exercise data':'Sensor data'}/></div>
        <div style={{width:'100%',height:255,minWidth:0}}><ResponsiveContainer width="100%" height="100%"><AreaChart data={d.timeline} margin={{left:0,right:10,top:10,bottom:0}}><defs><linearGradient id="activityFill" x1="0" x2="0" y1="0" y2="1"><stop offset="0%" stopColor="#159a8c" stopOpacity={.35}/><stop offset="100%" stopColor="#159a8c" stopOpacity={.02}/></linearGradient></defs><CartesianGrid strokeDasharray="3 3" vertical={false} stroke="var(--line)"/><XAxis dataKey="time" tickFormatter={v=>new Date(v).toLocaleString(undefined,{hour:'2-digit',day:'numeric',month:'short'})} minTickGap={36} tick={{fontSize:11,fill:'var(--muted)'}}/><YAxis allowDecimals={false} width={35} tick={{fontSize:11,fill:'var(--muted)'}}/><Tooltip labelFormatter={timeText} contentStyle={{background:'var(--surface)',color:'var(--ink)',border:'1px solid var(--line)',borderRadius:8}}/><Area type="monotone" dataKey="events" stroke="#159a8c" strokeWidth={2.5} fill="url(#activityFill)" isAnimationActive={false}/></AreaChart></ResponsiveContainer></div>
      </article>
      <article className="glass-card soc-card"><div><h2>Provider distribution</h2><p className="muted">Providers recorded in selected-period events, not provisioned regions</p></div><Bars rows={d.providers}/><div className="border-t pt-3 flex justify-between text-sm"><span>Registered active credentials</span><strong>{d.mode==='simulation'?'Not applicable':d.registered_sensors}</strong></div></article>
    </div>
    <div className="soc-columns">
      <article className="glass-card soc-card"><div className="flex justify-between gap-2"><div><h2>Priority findings</h2><p className="muted">Source-level heuristic risk · last 15 minutes</p></div><Link to="/detections" className="text-primary-700 text-sm inline-flex items-center gap-1">View all <ArrowRight size={15}/></Link></div>
      {d.top_findings.length?<div className="grid gap-2">{d.top_findings.map(f=><div key={f.ip} className="border rounded-lg p-3 grid gap-2"><div className="flex justify-between flex-wrap gap-2"><code>{f.ip}</code><Chip value={f.severity}/></div><p className="text-sm">{f.reasons.join(' · ')}</p><div className="flex items-center gap-3"><div className="soc-bar flex-1"><div style={{width:f.score+'%'}}/></div><span className="text-sm">{f.score}/100</span></div></div>)}</div>:<Empty>No flagged source in the last 15 minutes.</Empty>}
      <p className="muted">Historical baseline: {d.baseline.status} ({d.baseline.sample_count} samples). {d.analysis_truncated?'Analysis cap reached.':''}</p></article>
      <article className="glass-card soc-card"><h2>Observed services</h2><Bars rows={d.services}/><h2>Incident review</h2><Bars rows={Object.entries(d.incident_counts).map(([label,count])=>({label,count}))}/><Link to="/incidents" className="text-primary-700 text-sm">Open incident workflow →</Link></article>
    </div>
    <article className="glass-card soc-card"><div className="flex justify-between"><h2>Recent observations</h2><Link to="/alerts" className="text-primary-700 text-sm">Explore events →</Link></div><div className="soc-table-wrap"><table className="soc-table"><thead><tr><th>Source IP</th><th>Observation</th><th>Provider</th><th>Service</th><th>Observed</th></tr></thead><tbody>{d.recent.map((x,i)=><tr key={i}><td><code>{x.source_ip}</code></td><td>{x.event_type.replaceAll('_',' ')}</td><td><Chip value={x.provider}/></td><td>{x.service}</td><td><time dateTime={x.observed_at}>{timeText(x.observed_at)}</time></td></tr>)}</tbody></table></div>{!d.recent.length&&<Empty>No events in this period. Connect a sensor or start an exercise.</Empty>}</article>
    <p className="muted">Updated {timeText(d.as_of)} · Firewall enforcement is not verified.</p></>}
  </section>
}
