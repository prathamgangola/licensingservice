import { useState } from 'react'
import { issueLicense, renewLicense } from '../api'

/** Issue a new license, or renew an installation we already know. */
export default function IssueForm({ adminKey, onChanged, licenses }) {
  const [mode, setMode] = useState('issue')
  const [form, setForm] = useState({ tenant: '', installation_id: '', max_users: 25, valid_days: 365 })
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [copied, setCopied] = useState(false)

  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value })
  const known = [...new Set(licenses.map((l) => l.installation_id))]

  const submit = async (e) => {
    e.preventDefault()
    setError('')
    setResult(null)
    setCopied(false)
    try {
      const res = mode === 'issue'
        ? await issueLicense(adminKey, { tenant: form.tenant, installation_id: form.installation_id, max_users: Number(form.max_users), valid_days: Number(form.valid_days) })
        : await renewLicense(adminKey, { installation_id: form.installation_id, valid_days: Number(form.valid_days) })
      setResult(res)
      onChanged()
    } catch (err) {
      setError(err.status === 404 ? 'No license exists for that installation ID yet; issue one first.' : err.message)
    }
  }

  const copy = async () => {
    await navigator.clipboard.writeText(result.token)
    setCopied(true)
  }

  return (
    <section className="panel" aria-labelledby="issue-h">
      <h2 id="issue-h">{mode === 'issue' ? 'Issue a license' : 'Renew a license'}</h2>
      <div className="seg" role="group" aria-label="Mode">
        <button type="button" aria-pressed={mode === 'issue'} onClick={() => setMode('issue')}>Issue</button>
        <button type="button" aria-pressed={mode === 'renew'} onClick={() => setMode('renew')}>Renew</button>
      </div>

      <form onSubmit={submit}>
        {mode === 'issue' && (
          <label>Tenant<input value={form.tenant} onChange={set('tenant')} required /></label>
        )}
        <label>
          Installation ID
          <input value={form.installation_id} onChange={set('installation_id')} list="known-installations" required />
          <datalist id="known-installations">{known.map((k) => <option key={k} value={k} />)}</datalist>
        </label>
        <div className="row">
          {mode === 'issue' && (
            <label>Max users<input type="number" min="1" value={form.max_users} onChange={set('max_users')} required /></label>
          )}
          <label>Valid for (days)<input type="number" min="1" value={form.valid_days} onChange={set('valid_days')} required /></label>
        </div>
        {mode === 'renew' && <p className="hint">Keeps the tenant and user limit, and retires the old license for this installation.</p>}
        <button type="submit">{mode === 'issue' ? 'Issue license' : 'Renew license'}</button>
      </form>

      {error && <p className="error" role="alert">{error}</p>}
      {result && (
        <div className="token" data-testid="issued">
          <p>License #{result.license_id} issued. Give this token to the customer installation:</p>
          <textarea readOnly value={result.token} rows={4} aria-label="License token" />
          <button type="button" className="ghost" onClick={copy}>{copied ? 'Copied ✓' : 'Copy token'}</button>
        </div>
      )}
    </section>
  )
}
