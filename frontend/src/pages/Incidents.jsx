import { useState } from 'react'
import {useSearchParams} from 'react-router-dom'
import {Heading,Chip,Empty,timeText} from '../components/Operations'
import { useApiData } from '../hooks/useApi'
import api, {getMode} from '../services/api'

export default function Incidents({user}){
  const {data,loading,error,refetch}=useApiData(()=>api.getIncidents(),[])
  const detections=useApiData(()=>api.getDetections(15),[])
  const [params]=useSearchParams()
  const [ip,setIp]=useState(params.get('ip')||'')
  const [busy,setBusy]=useState(false)
  const [message,setMessage]=useState('')
  const mode=getMode()
  const execute=async (fn)=>{setBusy(true);setMessage('');try{const result=await fn();setMessage('Incident '+result.status+'. No firewall change.');setIp('');refetch()}catch(e){setMessage(e.message)}finally{setBusy(false)}}
  return <section className="soc-page">
    <Heading title="Incident review" description="Create, approve and track review plans from detected evidence. Firewall execution remains disabled."/>
    {user.role!=='viewer'&&<form className="glass-card p-5 flex flex-wrap gap-3 items-end" onSubmit={e=>{e.preventDefault();execute(()=>api.proposeIncident(ip,15))}}><label>Detected source (15 min)<select className="block" required value={ip} onChange={e=>setIp(e.target.value)}><option value="">Choose a detection</option>{(detections.data?.findings||[]).map(f=><option value={f.ip} key={f.ip}>{f.ip} · {f.severity}</option>)}</select></label><button type="submit" className="btn-primary" disabled={busy||!ip}>Create review plan</button>{detections.error&&<p role="alert">{detections.error}</p>}</form>}
    {message&&<p role="status" className="glass-card p-3">{message}</p>}{loading&&<p role="status">Loading incidents…</p>}{error&&<p role="alert">{error}</p>}
    {!loading&&!error&&!data?.length&&<Empty>Choose a detected source to create your first review plan.</Empty>}
    {(data||[]).map(item=><article key={item.id} className="glass-card p-5 space-y-3"><div className="flex flex-wrap justify-between"><strong><code>{item.source_ip}</code> · {item.severity}</strong><Chip value={item.status}/></div><p>{item.evidence.events} events · risk score {item.evidence.score}/100</p><ul className="list-disc pl-5">{item.evidence.reasons.map(r=><li key={r}>{r}</li>)}</ul><p className="text-sm text-dark-500">Proposed by {item.created_by} · {new Date(item.created_at).toLocaleString()}{item.reviewed_by?' · Reviewed by '+item.reviewed_by:''}</p>
      {user.role==='admin'&&<div className="flex flex-wrap gap-2">{item.status==='pending'&&<><button className="btn-primary" disabled={busy||(mode!=='simulation'&&item.created_by===user.username)} onClick={()=>execute(()=>api.transitionIncident(item.id,'approve'))}>Approve review</button><button className="btn-secondary" disabled={busy} onClick={()=>execute(()=>api.transitionIncident(item.id,'reject'))}>Reject</button></>}{mode==='simulation'&&item.status==='approved'&&<button className="btn-primary" disabled={busy} onClick={()=>execute(()=>api.transitionIncident(item.id,'simulate'))}>Simulate response</button>}{mode==='simulation'&&item.status==='simulated'&&<button className="btn-secondary" disabled={busy} onClick={()=>execute(()=>api.transitionIncident(item.id,'rollback'))}>Roll back simulation</button>}</div>}
    </article>)}
  </section>
}
