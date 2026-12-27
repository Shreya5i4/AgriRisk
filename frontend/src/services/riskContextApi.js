export async function fetchAgriculturalRiskContext(payload) {
  let response

  try {
    response = await fetch('/api/risk-context', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    })
  } catch {
    throw new Error('Agricultural risk context is temporarily unavailable.')
  }

  let body
  try {
    body = await response.json()
  } catch {
    throw new Error('Agricultural risk context is temporarily unavailable.')
  }

  if (!response.ok) {
    throw new Error('Agricultural risk context is temporarily unavailable.')
  }

  if (
    !body ||
    typeof body.apy_context?.matched !== 'boolean' ||
    typeof body.apy_context?.available !== 'boolean' ||
    typeof body.ml_context?.prediction_available !== 'boolean' ||
    !Array.isArray(body.data_disclaimer)
  ) {
    throw new Error('Agricultural risk context is temporarily unavailable.')
  }

  return body
}
