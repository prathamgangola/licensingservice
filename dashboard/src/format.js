export const REASONS = {
  valid: 'Valid',
  tampered_or_invalid: 'Tampered or invalid token',
  wrong_installation: 'Wrong installation',
  revoked: 'Revoked',
  expired: 'Expired',
  user_limit_exceeded: 'User limit exceeded',
}

export const reasonLabel = (r) => REASONS[r] ?? r

export function formatDate(iso) {
  if (!iso) return '—'
  return new Date(iso).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })
}

export function daysLeft(iso, now = Date.now()) {
  return Math.ceil((new Date(iso).getTime() - now) / 86_400_000)
}
