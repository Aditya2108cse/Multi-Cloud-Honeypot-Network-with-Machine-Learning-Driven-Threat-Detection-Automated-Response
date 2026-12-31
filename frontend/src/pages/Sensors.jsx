import { useEffect, useState } from 'react'
import api from '../services/api'
export default function Sensors() {
  const [name,setName]=useState('')
  const [mode,setMode]=useState('local')
  const [provider,setProvider]=useState('AWS')
  const [rows,setRows]=useState([])
  const [audit,setAudit]=useState([])
  const [credential,setCredential]=useState(null)
  const [error,setError]=useState('')
  const [busy,setBusy]=useState(false)
  async function load(){try{setRows(await api.sensors());setAudit(await api.getAudit())}catch(err){setError(err.message)}}
  useEffect(()=>{load()},[])
  async function enroll(e){
    e.preventDefault();setBusy(true);setError('');setCredential(null)
    try{setCredential(await api.enrollSensor({name,mode,provider:mode==='local'?'local':provider}));setName('');await load()}
    catch(err){setError(err.message)}finally{setBusy(false)}
  }
  async function revoke(id){
    if(!confirm('Revoke this sensor credential?'))return
    try{await api.revokeSensor(id);setCredential(null);await load()}catch(err){setError(err.message)}
  }
  return <div className="space-y-6">
    <div><h1 className="text-3xl font-bold text-dark-900">Sensor enrollment</h1><p className="text-dark-500">Register authorized event sources. This does not deploy infrastructure.</p></div>
    {error&&<p role="alert" className="text-red-600">{error}</p>}
    <form onSubmit={enroll} className="glass-card p-5 space-y-3">
      <label className="block">Sensor name<input required maxLength={80} value={name} onChange={e=>setName(e.target.value)} className="w-full border rounded p-2"/></label>
      <label className="block">Mode<select value={mode} onChange={e=>setMode(e.target.value)} className="w-full border rounded p-2"><option value="local">Local live</option><option value="cloud">Multi-cloud live</option></select></label>
      {mode==='cloud'&&<label className="block">Provider<select value={provider} onChange={e=>setProvider(e.target.value)} className="w-full border rounded p-2">{['AWS','Azure','GCP'].map(p=><option key={p}>{p}</option>)}</select></label>}
      <button className="btn-primary" disabled={busy}>Create sensor credential</button>
    </form>
    {credential&&<section className="glass-card p-5 space-y-2" role="status"><h2 className="font-semibold">Credential shown once</h2><p>Store this token securely on the authorized sensor. Revoke it if exposed.</p><code className="block break-all select-all">{credential.token}</code><button className="btn-secondary" onClick={()=>setCredential(null)}>Hide credential</button></section>}
    <section className="glass-card p-5 space-y-3"><h2 className="font-semibold">Registered sensors</h2>{rows.length===0&&<p>No sensors registered.</p>}{rows.map(row=><div key={row.id} className="border-b py-2 flex flex-wrap gap-3 items-center"><div className="flex-1"><strong>{row.name}</strong><p className="text-sm">{row.mode} · {row.provider} · {row.revoked?'Revoked':'Credential active (heartbeat not verified)'}</p></div>{!row.revoked&&<button className="btn-secondary" onClick={()=>revoke(row.id)}>Revoke</button>}</div>)}</section>
    <section className="glass-card p-5 space-y-3"><h2 className="font-semibold">Recent audit records (selected mode)</h2><p className="text-sm">Enrollment, revocation, import and simulation actions.</p>{audit.length===0&&<p>No records in this mode.</p>}{audit.map(row=><div key={row.id} className="border-b py-2"><strong>{row.action.replaceAll('_',' ')}</strong><p className="text-sm">{row.actor} · {row.recorded_at}</p></div>)}</section>
  </div>
}
