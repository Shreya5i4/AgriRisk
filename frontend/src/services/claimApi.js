async function request(path, options = {}) {
  const response = await fetch(`/api${path}`, {
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json', ...options.headers },
    ...options,
  })
  const body = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(body.detail || 'Claim service is unavailable.')
  return body
}

export const submitClaim = (payload) => request('/claims', { method: 'POST', body: JSON.stringify(payload) })
export const fetchMyClaims = async () => (await request('/claims')).claims
export const fetchAdminClaims = async () => (await request('/admin/claims')).claims
export const fetchAdminClaim = (id) => request(`/admin/claims/${id}`)
export const generateClaimReport = (id, { refresh = false } = {}) => request(`/admin/claims/${id}/report${refresh ? '?refresh=true' : ''}`, { method: 'POST' })
export const decideClaim = (id, status, message) => request(`/admin/claims/${id}/decision`, { method: 'POST', body: JSON.stringify({ status, message }) })
