import { useState } from 'react'
import { Globe, RefreshCw, ExternalLink } from 'lucide-react'
import { useApiData } from '../hooks/useApi'
import api from '../services/api'

const regions = ['North America','Europe','Asia','South America','Africa','Oceania']
export default function GeoMap(){
  const {data,loading,error,refetch}=useApiData(()=>api.getIntelligence(),[])
  const [region,setRegion]=useState('All')
  const [query,setQuery]=useState('')
  const [tab,setTab]=useState('history')
  const cases=data?.historical_cases||[]
  const feed=data?.kev
  const visible=cases.filter(c=>(region==='All'||c.region===region)&&[c.victim,c.type,c.year].join(' ').toLowerCase().includes(query.toLowerCase()))
  return <section className="space-y-5">
    <header className="flex flex-wrap items-center justify-between gap-3"><div><h1 className="text-3xl font-bold flex items-center gap-2"><Globe/> Global threat intelligence</h1><p className="text-dark-500">Documented incidents and public vulnerability intelligence. Not a live attack tracker.</p></div><button className="btn-secondary flex gap-2" onClick={refetch}><RefreshCw size={16}/> Refresh cached data</button></header>
    <div className="flex flex-wrap gap-2"><button className={tab==='history'?'btn-primary':'btn-secondary'} onClick={()=>{setTab('history');setQuery('')}}>Historical incidents</button><button className={tab==='feed'?'btn-primary':'btn-secondary'} onClick={()=>{setTab('feed');setQuery('')}}>Known exploited vulnerabilities</button></div>
    <label className="block">Search <input value={query} onChange={e=>setQuery(e.target.value)} className="border rounded-lg p-2 ml-2" placeholder="Search cases or CVEs"/></label>
    {loading&&<p role="status">Loading intelligence…</p>}{error&&<p role="alert">{error}</p>}
    {!loading&&!error&&tab==='history'&&<>
      <div className="glass-card p-5"><h2 className="font-semibold">Affected regions · schematic</h2><p className="text-sm text-dark-500">Counts in the curated dataset, not global totals. Locations indicate affected regions, not attacker origins.</p><div className="grid grid-cols-2 md:grid-cols-3 gap-3 mt-4"><button onClick={()=>setRegion('All')} aria-pressed={region==='All'} className="btn-secondary">All · {cases.length}</button>{regions.map(r=><button key={r} onClick={()=>setRegion(r)} aria-pressed={region===r} className={region===r?'btn-primary':'btn-secondary'}>{r} · {cases.filter(c=>c.region===r).length}</button>)}</div></div>
      {!visible.length&&<p>No curated cases for this selection.</p>}
      <div className="grid lg:grid-cols-2 gap-4">{visible.map(c=><article key={c.id} className="glass-card p-5 space-y-2"><p className="text-sm text-dark-500">{c.year} · {c.region} · {c.type}</p><h2 className="text-xl font-bold">{c.victim}</h2><p>{c.impact}</p><p><strong>Attribution:</strong> {c.origin}</p><h3 className="font-semibold">Prevention</h3><ul className="list-disc pl-5">{c.prevention.map(x=><li key={x}>{x}</li>)}</ul><a className="text-primary-700 inline-flex gap-2" href={c.source} target="_blank" rel="noreferrer">Primary source <ExternalLink size={16}/></a></article>)}</div>
    </>}
    {!loading&&!error&&tab==='feed'&&feed&&<><div className="glass-card p-4"><strong>CISA KEV · {feed.status}</strong><p>{feed.retrieved_at ? 'Retrieved '+new Date(feed.retrieved_at).toLocaleString()+' · '+feed.count+' catalog records':'No validated local cache. Operator can run the documented feed refresh command.'}</p><p>Vulnerabilities known to be exploited; not live incidents. Showing up to 100 newest entries.</p></div>{feed.entries.filter(x=>[x.cveID,x.vendorProject,x.product].join(' ').toLowerCase().includes(query.toLowerCase())).map(x=><article className="glass-card p-4" key={x.cveID}><h2 className="font-semibold">{x.cveID} · {x.vendorProject} {x.product}</h2><p>{x.vulnerabilityName}</p><p>Added {x.dateAdded} · Ransomware use: {x.knownRansomwareCampaignUse||'Unknown'}</p><p className="mt-2">{x.requiredAction}</p></article>)}<a href="https://www.cisa.gov/known-exploited-vulnerabilities-catalog" target="_blank" rel="noreferrer">Open official catalog</a></>}
  </section>
}
