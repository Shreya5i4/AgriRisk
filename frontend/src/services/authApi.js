async function authRequest(path, options = {}) {
  let response
  try {
    response = await fetch(`/api/auth/${path}`, {
      credentials: 'same-origin',
      ...options,
      headers: { 'Content-Type': 'application/json', ...options.headers },
    })
  } catch {
    throw new Error('Could not connect to AgriRisk. Check that the API is running.')
  }

  const body = await response.json().catch(() => null)
  if (!response.ok) throw new Error(body?.detail || 'Authentication could not be completed.')
  return body
}

export async function getCurrentUser() {
  const response = await fetch('/api/auth/me', { credentials: 'same-origin' })
  if (response.status === 401) return null
  const body = await response.json().catch(() => null)
  if (!response.ok || !body?.user) throw new Error(body?.detail || 'Could not load the account.')
  return body.user
}

export async function signIn(email, password) {
  return (await authRequest('login', { method: 'POST', body: JSON.stringify({ email, password }) })).user
}

export async function signUp(fullName, email, password) {
  return (await authRequest('register', {
    method: 'POST',
    body: JSON.stringify({ full_name: fullName, email, password }),
  })).user
}

export async function signOut() {
  await authRequest('logout', { method: 'POST', body: '{}' })
}
