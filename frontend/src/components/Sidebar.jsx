import { NavLink } from 'react-router-dom'
import { ShieldCheck, X, PanelLeftOpen } from 'lucide-react'

export default function Sidebar({isOpen,mobileOpen,onMobileClose,onExpand,navItems,systemStatus}){
  return <aside aria-label="Main navigation" className={`sentinel-sidebar ${isOpen?'expanded':'collapsed'} ${mobileOpen?'mobile-open':''}`}>
    <div className="sentinel-brand"><div className="sentinel-brand-icon"><ShieldCheck size={25}/></div><div className="sentinel-brand-text"><strong>SafeNet Sentinel</strong><small>Security operations</small></div><button className="sentinel-mobile-close" onClick={onMobileClose} aria-label="Close menu"><X size={20}/></button></div>
    <nav className="sentinel-nav">
      {navItems.map(({path,label,icon:Icon})=><NavLink end={path==='/'} key={path} to={path} onClick={onMobileClose} title={label} className={({isActive})=>'sentinel-link'+(isActive?' active':'')}><Icon size={19}/><span>{label}</span></NavLink>)}
    </nav>
    <div className="sentinel-sidebar-footer"><span className={'sentinel-status-dot '+(systemStatus.status==='operational'?'online':'')}/><span className="sentinel-brand-text">{systemStatus.status==='operational'?'Backend available':'Check backend status'}</span>{!isOpen&&<button onClick={onExpand} aria-label="Expand sidebar"><PanelLeftOpen size={18}/></button>}</div>
  </aside>
}
