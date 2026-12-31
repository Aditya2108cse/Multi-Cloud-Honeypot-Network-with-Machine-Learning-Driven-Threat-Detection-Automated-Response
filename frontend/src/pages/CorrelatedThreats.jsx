import {Link} from 'react-router-dom'
import {useApiData} from '../hooks/useApi'
import api from '../services/api'
import {Heading,Chip,Empty,timeText} from '../components/Operations'
export default function CorrelatedThreats(){
 const {data,loading,error,refetch}=useApiData(()=>api.getDetections(15),[])
 const rows=(data?.findings||[]).filter(x=>x.providers.length>=2)
 return <section className="soc-page"><Heading title="Cross-provider correlation" description="Sources observed by multiple providers in the last 15 minutes. Same-source correlation is not proof of attacker identity."><button className="btn-secondary" onClick={refetch}>Refresh</button></Heading>
 {error&&<p role="alert">{error}</p>}{loading&&!data&&<p>Analyzing…</p>}
 <div className="glass-card soc-card"><h2>{rows.length} correlated sources {data?.total_findings>500?'(limited to 500 findings)':''}</h2><div className="soc-table-wrap"><table className="soc-table"><thead><tr><th>Source</th><th>Providers</th><th>Events</th><th>Risk</th><th>Last seen</th><th>Action</th></tr></thead><tbody>{rows.map(f=><tr key={f.ip}><td><code>{f.ip}</code></td><td>{f.providers.join(', ')}</td><td>{f.events}</td><td><Chip value={f.severity}/></td><td>{timeText(f.last_seen)}</td><td><Link to={'/incidents?ip='+encodeURIComponent(f.ip)} className="text-primary-700">Review</Link></td></tr>)}</tbody></table></div>{!rows.length&&!loading&&<Empty>No matching cross-provider findings.</Empty>}</div></section>
}
