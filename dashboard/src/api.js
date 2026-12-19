// Thin client for the licensing service. The admin key is sent as X-Admin-Key.
const BASE = import.meta.env.VITE_API_URL ?? '/api'

export class ApiError extends Error {
  constructor(status, detail) {
    const reason = typeof detail === 'string' ? detail : detail?.reason ?? 'request failed'
    super(reason)
    this.status = status
    this.detail = detail
  }
}

async function request(path, { method = 'GET', key, body } = {}) {
  const res = await fetch(`${BASE}${path}`, {
    method,
    headers: { ...(key ? { 'X-Admin-Key': key } : {}), ...(body ? { 'content-type': 'application/json' } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  })
  const data = await res.json().catch(() => null)
  if (!res.ok) throw new ApiError(res.status, data?.detail ?? res.statusText)
  return data
}

export const listLicenses = (key) => request('/admin/licenses', { key })
export const issueLicense = (key, body) => request('/admin/licenses', { key, method: 'POST', body })
export const renewLicense = (key, body) => request('/admin/licenses/renew', { key, method: 'POST', body })
export const revokeLicense = (key, id) => request(`/admin/licenses/${id}/revoke`, { key, method: 'POST' })
export const getRedemptions = (key, id) => request(`/admin/licenses/${id}/redemptions`, { key })
// Public endpoint: what a product calls. A rejection throws ApiError with detail.reason.
export const redeem = (body) => request('/redeem', { method: 'POST', body })
