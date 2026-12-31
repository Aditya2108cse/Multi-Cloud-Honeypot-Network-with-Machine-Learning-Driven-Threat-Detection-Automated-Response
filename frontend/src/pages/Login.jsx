import { useState } from 'react'
import { ShieldCheck, Eye, EyeOff } from 'lucide-react'
import api from '../services/api'

function PasswordField({label,value,onChange,autoComplete,minLength}){
  const [visible,setVisible]=useState(false)
  return <label className="block">{label}<div className="relative mt-1">
    <input required minLength={minLength} maxLength={256} type={visible?'text':'password'} autoComplete={autoComplete} value={value} onChange={e=>onChange(e.target.value)} className="w-full p-3 pr-12 border border-beige-200 rounded-lg" />
    <button type="button" aria-label={visible?'Hide '+label.toLowerCase():'Show '+label.toLowerCase()} aria-pressed={visible} onClick={()=>setVisible(!visible)} className="absolute right-2 top-1/2 -translate-y-1/2 p-2 text-dark-500">{visible?<EyeOff size={20}/>:<Eye size={20}/>}</button>
  </div></label>
}

export default function Login({ onLogin }) {
  const [view,setView]=useState('login')
  const [username,setUsername]=useState('')
  const [password,setPassword]=useState('')
  const [confirm,setConfirm]=useState('')
  const [code,setCode]=useState('')
  const [error,setError]=useState('')
  const [notice,setNotice]=useState('')
  const [busy,setBusy]=useState(false)
  function change(next){
    setView(next);setPassword('');setConfirm('');setCode('');setError('');setNotice('')
  }
  async function submit(event){
    event.preventDefault();setError('');setNotice('')
    if(view!=='login' && password!==confirm){setError('Passwords do not match.');return}
    setBusy(true)
    try{
      if(view==='login'){onLogin(await api.login(username.trim(),password));setPassword('')}
      else {
        await (view==='register'?api.register(username.trim(),code.trim(),password):api.resetPassword(username.trim(),code.trim(),password))
        const message=view==='register'?'Account created. Sign in with your new password.':'Password changed. Old sessions were revoked. Sign in again.'
        change('login');setNotice(message)
      }
    }catch(err){setError(err.message)}
    finally{setBusy(false)}
  }
  const register=view==='register', login=view==='login'
  return <main className="sentinel-login min-h-screen flex items-center justify-center p-4 sm:p-6">
    <section className="glass-card p-6 sm:p-8 max-w-lg w-full space-y-5">
      <div className="flex items-center gap-3"><ShieldCheck className="w-10 h-10 text-primary-600 shrink-0"/><div><h1 className="text-2xl font-bold text-dark-900">SafeNet Sentinel</h1><p className="text-dark-500">{login?'Security operations sign in':register?'Create your account':'Recover your account'}</p></div></div>
      {!login&&<div className="rounded-lg bg-beige-100 p-3 text-sm space-y-2"><strong>{register?'Enrollment authorization':'Password recovery authorization'}</strong><p>For a local installation, open another terminal in the project folder and run:</p><code className="block break-all">.venv/bin/python -m backend.manage issue-code YOUR_ACCOUNT --purpose {register?'register':'reset'}{register?' --role viewer':''}</code><p>Replace YOUR_ACCOUNT with your username or email. Paste the single-use code below. Codes expire after 15 minutes. No email is sent.</p>{register&&<p>Already registered? <button type="button" className="text-primary-700 underline" disabled={busy} onClick={()=>change('reset')}>Recover your password</button>.</p>}</div>}
      <form onSubmit={submit} className="space-y-4">
        <label className="block">Username or email<input required maxLength={254} autoComplete="username" value={username} onChange={e=>setUsername(e.target.value)} placeholder={login?'admin or your registered email':'Your exact account identifier'} className="w-full mt-1 p-3 border border-beige-200 rounded-lg"/></label>
        {!login&&<label className="block">Authorization code<input required maxLength={100} type="password" autoComplete="off" value={code} onChange={e=>setCode(e.target.value)} className="w-full mt-1 p-3 border border-beige-200 rounded-lg"/></label>}
        <PasswordField key={view+'password'} label={login?'Password':'New password'} value={password} onChange={setPassword} autoComplete={login?'current-password':'new-password'} minLength={login?1:12}/>
        {!login&&<PasswordField key={view+'confirm'} label="Confirm password" value={confirm} onChange={setConfirm} autoComplete="new-password" minLength={12}/>}
        {error&&<p role="alert" className="text-red-600">{error}</p>}
        {notice&&<p role="status" className="text-primary-700">{notice}</p>}
        <button type="submit" className="btn-primary w-full" disabled={busy}>{busy?'Please wait…':login?'Sign in':register?'Create account':'Reset password'}</button>
      </form>
      {login?<div className="flex flex-wrap justify-between gap-3 text-sm"><button type="button" disabled={busy} className="text-primary-700 underline" onClick={()=>change('reset')}>Forgot password?</button><button type="button" disabled={busy} className="text-primary-700 underline" onClick={()=>change('register')}>Create account</button></div>:<button type="button" disabled={busy} className="text-primary-700 underline text-sm" onClick={()=>change('login')}>Back to sign in</button>}
      <p className="text-xs text-dark-500">No default credentials. Registration and recovery require local administrator authorization.</p>
    </section>
  </main>
}
