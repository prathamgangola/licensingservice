import { daysLeft, formatDate } from '../format'

export default function LicenseTable({ licenses, selectedId, onSelect, onRevoke }) {
  if (licenses.length === 0) return <p className="empty">No licenses yet. Issue the first one →</p>

  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>#</th><th>Tenant</th><th>Installation</th><th>Users</th><th>Expires</th><th>Status</th><th><span className="sr-only">Actions</span></th>
          </tr>
        </thead>
        <tbody>
          {licenses.map((l) => {
            const left = daysLeft(l.expires_at)
            return (
              <tr key={l.id} data-testid="license-row" className={l.id === selectedId ? 'selected' : ''}>
                <td>{l.id}</td>
                <td>{l.tenant}</td>
                <td className="mono">{l.installation_id}</td>
                <td>
                  <span title="Latest accepted redemption / licensed maximum">{l.users_in_use ?? '—'} / {l.max_users}</span>
                  {l.users_in_use != null && <meter min="0" max={l.max_users} value={l.users_in_use} aria-label="Seats in use" />}
                </td>
                <td>
                  {formatDate(l.expires_at)}
                  {l.status === 'active' && <small className={left <= 30 ? 'warn' : ''}> · {left}d left</small>}
                </td>
                <td><span className={`badge ${l.status}`} data-testid="license-status">{l.status}</span></td>
                <td className="actions">
                  <button className="ghost" onClick={() => onSelect(l.id === selectedId ? null : l.id)}>
                    {l.id === selectedId ? 'Hide log' : 'Log'}
                  </button>
                  {l.status !== 'revoked' && <button className="danger" onClick={() => onRevoke(l)}>Revoke</button>}
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
