import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Menu, PanelLeft, Search, Moon, Sun, LogOut, ShieldCheck } from 'lucide-react'

export default function Header({onMenuClick,onToggleSidebar,sidebarOpen,user,onLogout,navItems=[]}){
  const [query,setQuery]=useState('')
  const [dark,setDark]=useState(()=>document.documentElement.classList.contains('dark'))
  useEffect(()=>{document.documentElement.classList.toggle('dark',dark)},[dark])
  const matches=query.trim()?navItems.filter(x=>x.label.toLowerCase().includes(query.toLowerCase())):[]
  return <header className="sentinel-header">
    <div className="flex items-center gap-3 min-w-0">
      <button className="lg:hidden sentinel-icon-button" onClick={onMenuClick} aria-label="Open navigation"><Menu size={22}/></button>
      <button className="hidden lg:block sentinel-icon-button" onClick={onToggleSidebar} aria-label={sidebarOpen?'Collapse navigation':'Expand navigation'}><PanelLeft size={21}/></button>
      <div className="sentinel-search"><Search size={17}/><input aria-label="Find a page" placeholder="Find a page…" value={query} onChange={e=>setQuery(e.target.value)} onKeyDown={e=>{if(e.key==='Escape')setQuery('')}}/>{query&&<div className="sentinel-search-results">{matches.length?matches.map(x=><Link key={x.path} to={x.path} onClick={()=>setQuery('')}>{x.label}</Link>):<p>No matching pages</p>}</div>}</div>
      <span className="sentinel-mobile-brand">SafeNet</span>
    </div>
    <div className="flex items-center gap-2"><button className="sentinel-icon-button" onClick={()=>setDark(!dark)} aria-label={dark?'Light theme':'Dark theme'}>{dark?<Sun size={20}/>:<Moon size={20}/>}</button><div className="sentinel-user"><ShieldCheck size={19}/><div><strong>{user.username}</strong><small>{user.role}</small></div></div><button onClick={onLogout} aria-label="Sign out" title="Sign out" className="sentinel-icon-button"><LogOut size={20}/></button></div>
  </header>
}
