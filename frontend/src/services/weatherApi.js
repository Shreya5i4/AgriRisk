export async function fetchWeatherSummary(payload) {
  let response
  try {
    response = await fetch('/api/weather/daily', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    })
  } catch {
    throw new Error('Could not reach the weather service. Check that the API is running.')
  }
  const body = await response.json().catch(() => null)
  if (!response.ok) throw new Error(body?.detail || 'Weather data is unavailable for that request.')
  return body
}

export async function fetchDashboardStatus() {
  const response = await fetch('/api/dashboard/status')
  const body = await response.json().catch(() => null)
  if (!response.ok) throw new Error(body?.detail || 'Could not load service status.')
  return body
}
