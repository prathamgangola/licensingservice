import { useState } from 'react'
import { ApiError, redeem } from '../api'
import { reasonLabel } from '../format'

/** Plays the part of the product: paste a token and see what it would be told. */
export default function RedeemTester({ onRedeemed }) {
  const [form, setForm] = useState({ token: '', installation_id: '', users_in_use: 1 })
  const [verdict, setVerdict] = useState(null)
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value })

  const submit = async (e) => {
    e.preventDefault()
    try {
      const res = await redeem({ ...form, users_in_use: Number(form.users_in_use) })
      setVerdict({ ok: true, text: `Valid until ${new Date(res.expires_at).toLocaleDateString()}, up to ${res.max_users} users.` })
    } catch (err) {
      if (!(err instanceof ApiError)) return setVerdict({ ok: false, text: err.message })
      setVerdict({ ok: false, text: reasonLabel(err.detail?.reason ?? err.message) })
    }
    onRedeemed?.() // the attempt is now in the audit log either way
  }

  return (
    <section className="panel" aria-labelledby="test-h">
      <h2 id="test-h">Try a redemption</h2>
      <p className="hint">Acts as the product would. Edit one character of a token, or use another installation ID, and watch it fail.</p>
      <form onSubmit={submit}>
        <label>Token<textarea value={form.token} onChange={set('token')} rows={3} required /></label>
        <div className="row">
          <label>Installation ID<input value={form.installation_id} onChange={set('installation_id')} required /></label>
          <label>Users in use<input type="number" min="0" value={form.users_in_use} onChange={set('users_in_use')} required /></label>
        </div>
        <button type="submit">Redeem</button>
      </form>
      {verdict && (
        <p className={`verdict ${verdict.ok ? 'ok' : 'bad'}`} role="status" data-testid="verdict">
          <span className={`dot ${verdict.ok ? 'ok' : 'bad'}`} aria-hidden="true" />
          {verdict.ok ? 'Accepted' : 'Rejected'}: {verdict.text}
        </p>
      )}
    </section>
  )
}
