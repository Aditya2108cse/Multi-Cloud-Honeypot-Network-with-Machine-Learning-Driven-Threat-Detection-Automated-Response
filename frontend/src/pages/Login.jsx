import { useState } from 'react'
import { ShieldCheck } from 'lucide-react'
import api from '../services/api'

export default function Login({ onLogin }) {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  async function submit(event) {
    event.preventDefault(); setBusy(true); setError('')
    try { onLogin(await api.login(username, password)); setPassword('') }
    catch (err) { setError(err.message) }
    finally { setBusy(false) }
  }
  return <main className="sentinel-login min-h-screen flex items-center justify-center p-4 sm:p-6">
    <section className="glass-card p-6 sm:p-8 max-w-md w-full space-y-6">
      <div className="flex items-center gap-3">
        <ShieldCheck className="w-10 h-10 text-primary-600" />
        <div><h1 className="text-2xl font-bold text-dark-900">SafeNet Sentinel</h1><p className="text-dark-500">Security operations sign in</p></div>
      </div>
      <form onSubmit={submit} className="space-y-4">
        <label className="block">Username<input required autoComplete="username" value={username} onChange={e=>setUsername(e.target.value)} className="w-full mt-1 p-3 border border-beige-200 rounded-lg" /></label>
        <label className="block">Password<input required type="password" autoComplete="current-password" value={password} onChange={e=>setPassword(e.target.value)} className="w-full mt-1 p-3 border border-beige-200 rounded-lg" /></label>
        {error && <p role="alert" className="text-red-600">{error}</p>}
        <button type="submit" className="btn-primary w-full" disabled={busy}>{busy?'Signing in…':'Sign in'}</button>
      </form>
      <p className="text-xs text-dark-500">Accounts are created by an authorized administrator. No default credentials.</p>
    </section>
  </main>
}
