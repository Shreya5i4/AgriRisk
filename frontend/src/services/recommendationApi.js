export async function requestRecommendation(question, context) {
  let response
  try {
    response = await fetch('/api/recommendations', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question, context, top_k: 5 }),
    })
  } catch {
    throw new Error('The recommendation service could not reach the backend.')
  }

  const body = await response.json().catch(() => null)
  if (!response.ok) {
    throw new Error(body?.detail || 'The recommendation service is unavailable.')
  }
  if (typeof body?.answer !== 'string' || !Array.isArray(body.sources)) {
    throw new Error('The recommendation service returned an unexpected response.')
  }
  return body
}
