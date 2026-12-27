const allowedStatuses = new Set([
  'verified',
  'illustrative',
  'insufficient_verified_inputs',
])

export async function submitAssessment(payload) {
  let response

  try {
    response = await fetch('/api/assessment', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    })
  } catch {
    throw new Error('AgriRisk could not reach the backend. Check that the API is running and try again.')
  }

  let body
  try {
    body = await response.json()
  } catch {
    throw new Error('The backend returned an unreadable response. Please try again.')
  }

  if (response.status === 422) {
    const details = Array.isArray(body.detail)
      ? body.detail
          .map((issue) => {
            const field = Array.isArray(issue.loc) ? issue.loc.slice(1).join('.') : ''
            return field ? `${field}: ${issue.msg}` : issue.msg
          })
          .filter(Boolean)
          .join('; ')
      : 'One or more values do not match the assessment requirements.'
    throw new Error(`Please review the form: ${details}`)
  }

  if (!response.ok) {
    throw new Error(body.detail || 'The backend could not complete this assessment. Please try again.')
  }

  if (
    !body ||
    !allowedStatuses.has(body.status) ||
    typeof body.assessment_type !== 'string' ||
    !(body.estimated_amount_inr === null || Number.isFinite(body.estimated_amount_inr)) ||
    !Array.isArray(body.missing_inputs) ||
    !Array.isArray(body.assumptions) ||
    !Array.isArray(body.policy_basis)
  ) {
    throw new Error('The backend response did not match the expected assessment format.')
  }

  return body
}
