const statusCopy = {
  verified: {
    label: 'Verified assessment',
    message: 'The required assessment inputs were marked as verified.',
  },
  illustrative: {
    label: 'Illustrative assessment',
    message: 'This is an illustrative estimate based on the information provided. It is not an official PMFBY claim settlement.',
  },
  insufficient_verified_inputs: {
    label: 'Insufficient verified inputs',
    message: 'Additional verified information is required before a defensible assessment can be made.',
  },
}

const fieldLabels = {
  state: 'State / UT',
  district: 'District',
  insurance_unit: 'Insurance Unit',
  crop: 'Crop',
  crop_year: 'Crop year',
  season: 'Season',
  peril: 'Peril',
  event_date: 'Event date',
  loss_type: 'Assessment type',
  insured_area_hectares: 'Insured area',
  notified_sum_insured_per_hectare: 'Notified Sum Insured / ha',
  available_sum_insured: 'Available Sum Insured',
  threshold_yield: 'Threshold Yield',
  actual_yield: 'Actual Yield',
  affected_area_percentage: 'Affected area',
  crop_loss_percentage: 'Crop loss',
  prior_claim_amount: 'Prior claim amount',
  indemnity_level: 'Indemnity level',
  policy_enrollment_confirmed: 'Policy enrollment confirmed',
  policy_enrollment_verified: 'Enrollment record verified',
  premium_paid_before_peril: 'Premium paid before peril',
  premium_status_verified: 'Premium status verified',
  policy_verified: 'Policy verified',
  insured_area_verified: 'Insured area verified',
  sum_insured_verified: 'Sum Insured verified',
  available_sum_insured_verified: 'Available Sum Insured verified',
  official_yield_verified: 'Official yields verified',
  notification_applicable: 'Notification applicable',
  notification_verified: 'Notification verified',
  eligibility_confirmed: 'Eligibility confirmed',
  affected_area_eligible: 'Affected-area eligibility confirmed',
  harvest_timing_eligible: 'Harvest timing eligible',
  loss_assessment_verified: 'Loss assessment verified',
  user_assumptions: 'User assumptions',
  sum_insured: 'Sum Insured',
  amount_before_zero_floor: 'Amount before zero floor',
  yield_shortfall: 'Yield shortfall',
  shortfall_ratio: 'Yield shortfall ratio',
  benefit_rate: 'Benefit rate',
  negative_claim_floor_applied: 'Negative claim floor applied',
}

const assessmentLabels = {
  yield_based: 'Yield based',
  prevented_sowing: 'Prevented sowing',
  localized_calamity: 'Localized calamity',
  post_harvest_loss: 'Post-harvest loss',
}

const moneyFormatter = new Intl.NumberFormat('en-IN', {
  style: 'currency',
  currency: 'INR',
  maximumFractionDigits: 2,
})

function formatValue(key, value) {
  if (typeof value === 'boolean') return value ? 'Yes' : 'No'
  if (Array.isArray(value)) return value.join(', ')
  if (typeof value === 'number') {
    if (key.includes('percentage') || key === 'indemnity_level' || key === 'benefit_rate') {
      return `${new Intl.NumberFormat('en-IN', { maximumFractionDigits: 2 }).format(value * 100)}%`
    }
    if (key.includes('sum_insured') || key.includes('claim_amount') || key === 'amount_before_zero_floor') {
      return moneyFormatter.format(value)
    }
    return new Intl.NumberFormat('en-IN', { maximumFractionDigits: 4 }).format(value)
  }
  return String(value)
}

function InputList({ values }) {
  const entries = Object.entries(values || {})
  if (!entries.length) return <p className="empty-detail">No assessment inputs were used.</p>

  return (
    <dl className="detail-list">
      {entries.map(([key, value]) => (
        <div className="detail-row" key={key}>
          <dt>{fieldLabels[key] || key.replaceAll('_', ' ')}</dt>
          <dd>{formatValue(key, value)}</dd>
        </div>
      ))}
    </dl>
  )
}

function DetailSection({ title, count, children }) {
  return (
    <section className="result-section">
      <div className="result-section-heading">
        <h3>{title}</h3>
        {count != null && <span>{count}</span>}
      </div>
      {children}
    </section>
  )
}

export default function AssessmentResult({ result }) {
  if (!result) {
    return (
      <aside className="result-panel panel result-empty" aria-label="Assessment result">
        <div className="empty-mark" aria-hidden="true">₹</div>
        <p className="section-kicker">Assessment result</p>
        <h2>Results appear here</h2>
        <p>Submit an assessment to see the amount, calculation details, inputs, and policy references returned by the backend.</p>
      </aside>
    )
  }

  const status = statusCopy[result.status]
  const isInsufficient = result.status === 'insufficient_verified_inputs'
  const showAmount = !isInsufficient && typeof result.estimated_amount_inr === 'number'
  const calculationEntries = Object.entries(result.calculation || {}).filter(([key]) => key !== 'formula')

  return (
    <aside className="result-panel panel" aria-label="Assessment result" aria-live="polite">
      <div className="result-topline">
        <p className="section-kicker">Assessment result</p>
        <span className={`status-badge status-${result.status}`}>
          <span className="status-dot" aria-hidden="true" />
          {status.label}
        </span>
      </div>

      <p className={`result-notice notice-${result.status}`}>{status.message}</p>

      <div className="amount-block">
        <p className="amount-label">{result.status === 'illustrative' ? 'Illustrative Assessment Amount' : 'Estimated Assessment Amount'}</p>
        {showAmount ? (
          <p className="result-amount">{moneyFormatter.format(result.estimated_amount_inr)}</p>
        ) : (
          <p className="amount-unavailable">Amount not calculated</p>
        )}
        <p className="result-type">{assessmentLabels[result.assessment_type] || result.assessment_type}</p>
      </div>

      {result.calculation?.formula && (
        <DetailSection title="Calculation breakdown">
          <p className="formula-text">{result.calculation.formula}</p>
          <dl className="detail-list calculation-list">
            {calculationEntries.map(([key, value]) => (
              <div className="detail-row" key={key}>
                <dt>{fieldLabels[key] || key.replaceAll('_', ' ')}</dt>
                <dd>{formatValue(key, value)}</dd>
              </div>
            ))}
            {showAmount && (
              <div className="detail-row calculation-total">
                <dt>Estimated amount returned by backend</dt>
                <dd>{moneyFormatter.format(result.estimated_amount_inr)}</dd>
              </div>
            )}
          </dl>
        </DetailSection>
      )}

      <DetailSection title="Inputs used">
        <InputList values={result.inputs_used} />
      </DetailSection>

      {result.missing_inputs?.length > 0 && (
        <DetailSection title="Missing inputs" count={result.missing_inputs.length}>
          <ul className="plain-list">
            {result.missing_inputs.map((input) => (
              <li key={input}>{fieldLabels[input] || input.replaceAll('_', ' ')}</li>
            ))}
          </ul>
        </DetailSection>
      )}

      {result.blocking_reasons?.length > 0 && (
        <DetailSection title="Eligibility / validation notes">
          <ul className="plain-list">
            {result.blocking_reasons.map((reason) => <li key={reason}>{reason}</li>)}
          </ul>
        </DetailSection>
      )}

      <DetailSection title="Assumptions" count={result.assumptions?.length || 0}>
        {result.assumptions?.length ? (
          <ul className="plain-list">
            {result.assumptions.map((assumption, index) => <li key={`${index}-${assumption}`}>{assumption}</li>)}
          </ul>
        ) : (
          <p className="empty-detail">No assumptions were returned.</p>
        )}
      </DetailSection>

      <DetailSection title="Policy basis" count={result.policy_basis?.length || 0}>
        <div className="policy-list">
          {result.policy_basis?.map((reference) => (
            <article className="policy-reference" key={`${reference.source}-${reference.page}-${reference.chunk_id}`}>
              <div className="policy-reference-heading">
                <span>{reference.source}</span>
                <span>Page {reference.page}</span>
              </div>
              <p>{reference.rule}</p>
              <code>{reference.chunk_id}</code>
            </article>
          ))}
        </div>
      </DetailSection>
    </aside>
  )
}