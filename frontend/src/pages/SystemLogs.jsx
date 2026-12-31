import {useState} from 'react'
import {useApiData} from '../hooks/useApi'
import api,{getMode} from '../services/api'
import {Heading,Empty,timeText,downloadFile,csvCell} from '../components/Operations'
function Audit(){
 const {data,error,loading,refetch}=useApiData(()=>api.getAudit(),[])
 const [q,setQ]=useState('')
 const rows=(data||[]).filter(x=>[x.actor,x.action,x.detail].join(' ').toLowerCase().includes(q.toLowerCase()))
 return <section className="soc-page"><Heading title="Audit trail" description="Persisted administrator and analyst activity for this workspace."><button className="btn-secondary" onClick={refetch}>Refresh</button><button className="btn-primary" disabled={!rows.length} onClick={()=>downloadFile('sentinel-'+getMode()+'-audit.csv',['mode,actor,action,recorded_at,detail',...rows.map(x=>[x.mode,x.actor,x.action,x.recorded_at,x.detail].map(csvCell).join(','))].join('\n'),'text/csv')}>Export CSV</button></Heading><div className="glass-card soc-card"><input className="input-field" aria-label="Search audit" value={q} onChange={e=>setQ(e.target.value)} placeholder="Search actor or action"/><p className="muted">Showing {rows.length} of {(data||[]).length} loaded entries (latest 100)</p>{error&&<p role="alert">{error}</p>}{loading&&!data&&<p>Loading…</p>}<div className="soc-table-wrap"><table className="soc-table"><thead><tr><th>Time</th><th>Actor</th><th>Action</th><th>Detail</th></tr></thead><tbody>{rows.map(x=><tr key={x.id}><td>{timeText(x.recorded_at)}</td><td>{x.actor}</td><td>{x.action.replaceAll('_',' ')}</td><td><code>{x.detail}</code></td></tr>)}</tbody></table></div>{!rows.length&&!loading&&<Empty>No matching audit records.</Empty>}</div></section>
}
export default function SystemLogs({user}){return user.role==='admin'?<Audit/>:<Empty>Administrator access required.</Empty>}
