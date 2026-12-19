import { useEffect, useState } from 'react'
import { getRedemptions } from '../api'
import { formatDate, reasonLabel } from '../format'

/** Audit trail for one license: every redemption attempt, accepted or not. */
export default function RedemptionLog({ adminKey, license, refreshKey }) {
  const [rows, setRows] = useState(null)

  useEffect(() => {
    let live = true
    getRedemptions(adminKey, license.id).then((r) => live && setRows(r)).catch(() => live && setRows([]))
    return () => { live = false }
  }, [adminKey, license.id, refreshKey])

  return (
    <section className="log" aria-label={`Redemption log for license ${license.id}`}>
      <h3>Redemption log · license #{license.id}</h3>
      {rows === null ? <p>Loading…</p> : rows.length === 0 ? <p className="empty">Never redeemed.</p> : (
        <ol>
          {[...rows].reverse().map((r, i) => (
            <li key={i} data-testid="log-entry">
              <span className={`dot ${r.accepted ? 'ok' : 'bad'}`} aria-hidden="true" />
              <strong>{r.accepted ? 'Accepted' : 'Rejected'}</strong>
              <span>{reasonLabel(r.reason)}</span>
              <span className="muted">{r.users_in_use} users</span>
              <time className="muted">{formatDate(r.redeemed_at)}</time>
            </li>
          ))}
        </ol>
      )}
    </section>
  )
}
