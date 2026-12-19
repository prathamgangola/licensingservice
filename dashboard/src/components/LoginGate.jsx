import { useState } from 'react'
import { ApiError, listLicenses } from '../api'

export default function LoginGate({ onSignIn }) {
  const [value, setValue] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const submit = async (e) => {
    e.preventDefault()
    setBusy(true)
    try {
      await listLicenses(value) // the cheapest authenticated call doubles as a key check
      onSignIn(value)
    } catch (err) {
      setError(err instanceof ApiError && err.status === 401 ? 'That admin key is not valid.' : `Can’t reach the service: ${err.message}`)
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="login" onSubmit={submit}>
      <h1>Licensing <em>admin</em></h1>
      <label>
        Admin key
        <input type="password" value={value} onChange={(e) => setValue(e.target.value)} autoFocus required />
      </label>
      {error && <p className="error" role="alert">{error}</p>}
      <button type="submit" disabled={busy || !value}>{busy ? 'Checking…' : 'Sign in'}</button>
      <p className="hint">The key lives in this tab’s session storage only.</p>
    </form>
  )
}
