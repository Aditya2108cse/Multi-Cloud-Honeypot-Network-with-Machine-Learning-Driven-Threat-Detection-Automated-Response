import {Link} from 'react-router-dom'
import {useApiData} from '../hooks/useApi'
import api,{getMode} from '../services/api'
import ProviderStatus from './ProviderStatus'
import {Heading,Chip,Empty,timeText} from '../components/Operations'
function ExerciseResponse(){const {data,error,loading,refetch}=useApiData(()=>api.getIncidents(),[]);return <section className="soc-page"><Heading title="Response status" description="Recorded exercise responses and rollback state. No real firewall rules are changed."><button className="btn-secondary" onClick={refetch}>Refresh</button><Link className="btn-primary" to="/incidents">Incident review</Link></Heading>{error&&<p role="alert">{error}</p>}<div className="glass-card soc-card"><h2>Review and response records</h2><div className="soc-table-wrap"><table className="soc-table"><thead><tr><th>Source</th><th>Risk</th><th>State</th><th>Updated</th></tr></thead><tbody>{(data||[]).map(x=><tr key={x.id}><td><code>{x.source_ip}</code></td><td><Chip value={x.severity}/></td><td><Chip value={x.status}/></td><td>{timeText(x.updated_at)}</td></tr>)}</tbody></table></div>{!data?.length&&!loading&&<Empty>Create a review plan from a detection to see its response status.</Empty>}</div></section>}
export default function BlockedIPs(){return getMode()==='simulation'?<ExerciseResponse/>:<ProviderStatus/>}
