import {useState} from 'react'
import {Link} from 'react-router-dom'
import {Search,Download,RefreshCw} from 'lucide-react'
import {useApiData} from '../hooks/useApi'
import api,{getMode} from '../services/api'
import {Heading,Chip,Empty,timeText,downloadFile,csvCell,displayMode} from '../components/Operations'
export default function Alerts(){
 const [q,setQ]=useState(''),[provider,setProvider]=useState('all'),[kind,setKind]=useState('all')
 const {data,loading,error,refetch}=useApiData(()=>api.getEvents(500),[])
 const detections=useApiData(()=>api.getDetections(15),[])
 const risk=new Map((detections.data?.findings||[]).map(f=>[f.ip,f]))
 const rows=(data||[]).filter(x=>(provider==='all'||x.provider===provider)&&(kind==='all'||x.event_type===kind)&&[x.source_ip,x.event_type,x.service,x.provider].join(' ').toLowerCase().includes(q.toLowerCase()))
 const exportRows=()=>downloadFile('sentinel-'+getMode()+'-events.csv',['mode,source_ip,provider,event_type,service,observed_at',...rows.map(x=>[x.mode,x.source_ip,x.provider,x.event_type,x.service,x.observed_at].map(csvCell).join(','))].join('\n'),'text/csv;charset=utf-8')
 return <section className="soc-page"><Heading title="Event explorer" description="Search normalized observations. Source risk describes recent behavior, not an individual event verdict."><button className="btn-secondary" onClick={refetch}><RefreshCw size={16}/></button><button className="btn-primary flex items-center gap-2" onClick={exportRows} disabled={!rows.length}><Download size={16}/> Export CSV</button></Heading>
 <div className="glass-card soc-card"><div className="soc-filter"><Search size={18}/><input aria-label="Search events" placeholder="Source IP, service, event type…" value={q} onChange={e=>setQ(e.target.value)}/><select aria-label="Provider" value={provider} onChange={e=>setProvider(e.target.value)}><option value="all">All providers</option>{[...new Set((data||[]).map(x=>x.provider))].map(x=><option key={x}>{x}</option>)}</select><select aria-label="Event type" value={kind} onChange={e=>setKind(e.target.value)}><option value="all">All event types</option>{[...new Set((data||[]).map(x=>x.event_type))].map(x=><option value={x} key={x}>{x.replaceAll('_',' ')}</option>)}</select></div><p className="muted">{rows.length} of {(data||[]).length} loaded · up to 500 most recent received events · {displayMode(getMode())}</p></div>
 {error&&<p role="alert">{error}</p>}{detections.error&&<p role="status">Risk data unavailable: {detections.error}</p>}{loading&&!data&&<p>Loading events…</p>}
 <div className="glass-card soc-card"><div className="soc-table-wrap"><table className="soc-table"><thead><tr><th>Source IP</th><th>Event</th><th>Provider</th><th>Service</th><th>Source risk</th><th>Observed</th><th>Evidence</th></tr></thead><tbody>{rows.map(x=><tr key={x.id}><td><code>{x.source_ip}</code></td><td>{x.event_type.replaceAll('_',' ')}</td><td><Chip value={x.provider}/></td><td>{x.service}</td><td><Chip value={risk.get(x.source_ip)?.severity||'Not flagged'}/></td><td><time dateTime={x.observed_at}>{timeText(x.observed_at)}</time></td><td>{risk.has(x.source_ip)?<Link to={'/detections?ip='+encodeURIComponent(x.source_ip)} className="text-primary-700">Review</Link>:'—'}</td></tr>)}</tbody></table></div>{!rows.length&&!loading&&<Empty>No matching observations.</Empty>}</div>
 </section>
}
