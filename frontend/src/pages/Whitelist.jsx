import {useState} from 'react'
import {useApiData} from '../hooks/useApi'
import api from '../services/api'
import {Heading,Empty,timeText} from '../components/Operations'
export default function Whitelist({user}){
 const {data,error,loading,refetch}=useApiData(()=>api.getReviewExceptions(),[])
 const [network,setNetwork]=useState(''),[note,setNote]=useState(''),[status,setStatus]=useState(''),[busy,setBusy]=useState(false)
 async function change(fn){setBusy(true);setStatus('');try{await fn();setStatus('Review note saved.');setNetwork('');setNote('');refetch()}catch(e){setStatus(e.message)}finally{setBusy(false)}}
 return <section className="soc-page"><Heading title="Trusted network notes" description="Document known networks for analyst review. These notes do not suppress detections or modify firewall rules."/>
 {user.role==='admin'&&<form className="glass-card soc-card" onSubmit={e=>{e.preventDefault();change(()=>api.addReviewException(network,note))}}><h2>Add a review note</h2><div className="soc-filter"><input aria-label="IP or CIDR" required maxLength={64} placeholder="192.0.2.0/24" value={network} onChange={e=>setNetwork(e.target.value)}/><input aria-label="Reason" required maxLength={300} placeholder="Why this network is trusted" value={note} onChange={e=>setNote(e.target.value)}/><button className="btn-primary" disabled={busy}>Add note</button></div></form>}
 {status&&<p role="status">{status}</p>}{error&&<p role="alert">{error}</p>}{loading&&!data&&<p>Loading notes…</p>}
 <div className="glass-card soc-card"><h2>Workspace review notes</h2>{(data||[]).map(x=><article className="border rounded-lg p-3 flex flex-wrap justify-between gap-2" key={x.id}><div><code>{x.network}</code><p>{x.note}</p><p className="muted">{x.created_by} · {timeText(x.created_at)}</p></div>{user.role==='admin'&&<button className="btn-secondary" disabled={busy} onClick={()=>{if(confirm('Remove this review note?'))change(()=>api.removeReviewException(x.id))}}>Remove</button>}</article>)}{!data?.length&&!loading&&<Empty>No trusted network notes recorded.</Empty>}</div></section>
}
