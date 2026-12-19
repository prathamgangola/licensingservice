import { useCallback, useEffect, useState } from 'react'
import { ApiError, listLicenses, revokeLicense } from './api'
import LoginGate from './components/LoginGate'
import LicenseTable from './components/LicenseTable'
import IssueForm from './components/IssueForm'
import RedemptionLog from './components/RedemptionLog'
import RedeemTester from './components/RedeemTester'

export default function App() {
  const [key, setKey] = useState(() => sessionStorage.getItem('adminKey') ?? '')
  const [licenses, setLicenses] = useState([])
  const [selectedId, setSelectedId] = useState(null)
  const [error, setError] = useState('')

  const signOut = useCallback(() => {
    sessionStorage.removeItem('adminKey')
    setKey('')
    setLicenses([])
    setSelectedId(null)
  }, [])

  const refresh = useCallback(async () => {
    try {
      setLicenses(await listLicenses(key))
      setError('')
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) signOut()
      else setError(e.message)
    }
  }, [key, signOut])

  useEffect(() => {
    // Fetch on sign-in; every later change calls refresh() itself.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    if (key) refresh()
  }, [key, refresh])

  if (!key) {
    return <LoginGate onSignIn={(k) => { sessionStorage.setItem('adminKey', k); setKey(k) }} />
  }

  const selected = licenses.find((l) => l.id === selectedId) ?? null
  const counts = licenses.reduce((c, l) => ({ ...c, [l.status]: (c[l.status] ?? 0) + 1 }), {})

  const revoke = async (l) => {
    if (!window.confirm(`Revoke license #${l.id} for ${l.tenant}? It stops working immediately.`)) return
    try {
      await revokeLicense(key, l.id)
      await refresh()
    } catch (e) {
      setError(e.message)
    }
  }

  return (
    <div className="app">
      <header className="bar">
        <h1>Licensing <em>admin</em></h1>
        <button className="ghost" onClick={signOut}>Sign out</button>
      </header>

      {error && <p className="error" role="alert">{error}</p>}

      <dl className="stats" aria-label="Summary">
        {['active', 'expired', 'revoked'].map((s) => (
          <div key={s}>
            <dt>{s}</dt>
            <dd data-testid={`count-${s}`}>{counts[s] ?? 0}</dd>
          </div>
        ))}
      </dl>

      <div className="grid">
        <section aria-labelledby="licenses-h">
          <h2 id="licenses-h">Licenses</h2>
          <LicenseTable
            licenses={licenses}
            selectedId={selectedId}
            onSelect={setSelectedId}
            onRevoke={revoke}
          />
          {selected && <RedemptionLog adminKey={key} license={selected} refreshKey={licenses} />}
        </section>

        <aside>
          <IssueForm adminKey={key} onChanged={refresh} licenses={licenses} />
          <RedeemTester onRedeemed={refresh} />
        </aside>
      </div>
    </div>
  )
}
