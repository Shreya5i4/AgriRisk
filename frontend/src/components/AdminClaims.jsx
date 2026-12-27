import { useCallback, useEffect, useState } from 'react'
import { decideClaim, fetchAdminClaim, fetchAdminClaims, generateClaimReport } from '../services/claimApi.js'
import PolicyRecommendation from './PolicyRecommendation.jsx'

function ClaimReviewSummary({ claim }) {
  const inputs = claim.assessment_inputs
  const assessment = claim.assessment_result
  const detailItems = [
    ['Claimant', claim.user_name],
    ['Crop', inputs.crop],
    ['Crop year and season', [inputs.crop_year, inputs.season].filter(Boolean).join(' · ')],
    ['Location', [inputs.district, inputs.state].filter(Boolean).join(', ')],
    ['Claim type', inputs.loss_type?.replaceAll('_', ' ')],
    ['Incident', [inputs.peril, inputs.event_date].filter(Boolean).join(' · ')],
    ['Insured area', inputs.insured_area_hectares ? `${inputs.insured_area_hectares} hectares` : 'Not provided'],
  ]
  const statusText = assessment.status === 'insufficient_verified_inputs'
    ? 'More policy information is needed'
    : assessment.status === 'illustrative' ? 'Indicative estimate' : 'Calculation from submitted inputs'

  return <>
    <section className="review-summary-block"><div className="summary-block-heading"><div><p className="section-kicker">Claim information</p><h3>Submitted details</h3></div><span className="summary-reference">Claim #{claim.id}</span></div>
      <dl className="claim-summary-grid">{detailItems.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value || 'Not provided'}</dd></div>)}</dl>
      <div className="claim-narrative"><span>What the claimant reported</span><p>{inputs.incident_description || 'No incident description was provided.'}</p></div>
    </section>
    <section className="review-summary-block assessment-summary"><div className="summary-block-heading"><div><p className="section-kicker">Initial calculation</p><h3>{statusText}</h3></div>{assessment.estimated_amount_inr == null ? <strong className="summary-amount unavailable">Not calculated</strong> : <strong className="summary-amount">₹{Number(assessment.estimated_amount_inr).toLocaleString('en-IN')}</strong>}</div>
      <p className="summary-explainer">This is an initial calculation from the information provided. It is not an approval or final settlement.</p>
      {assessment.missing_inputs?.length > 0 && <div className="assessment-followup"><strong>Information to verify</strong><ul>{assessment.missing_inputs.map((item) => <li key={item}>{item.replaceAll('_', ' ')}</li>)}</ul></div>}
      {assessment.blocking_reasons?.length > 0 && <div className="assessment-followup"><strong>Review notes</strong><ul>{assessment.blocking_reasons.map((item) => <li key={item}>{item.replaceAll('_', ' ')}</li>)}</ul></div>}
    </section>
  </>
}

function ClaimWeatherContext({ weather }) {
  if (!weather) return null
  return <section className="review-summary-block claim-weather-context">
    <div className="summary-block-heading"><div><p className="section-kicker">Weather context</p><h3>{weather.status === 'available' ? weather.place : 'Weather unavailable'}</h3></div>{weather.period && <span className="summary-reference">{weather.period.start} – {weather.period.end}</span>}</div>
    {weather.status === 'available'
      ? <><dl className="claim-summary-grid weather-summary-grid">{[
        ['Average temperature', weather.summary?.avg_temperature == null ? 'Unavailable' : `${weather.summary.avg_temperature} °C`],
        ['Temperature range', weather.summary?.min_temperature == null || weather.summary?.max_temperature == null ? 'Unavailable' : `${weather.summary.min_temperature}–${weather.summary.max_temperature} °C`],
        ['Precipitation', weather.summary?.total_precipitation == null ? 'Unavailable' : `${weather.summary.total_precipitation} mm`],
        ['Average humidity', weather.summary?.avg_humidity == null ? 'Unavailable' : `${weather.summary.avg_humidity}%`],
      ].map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl><p className="summary-explainer">Source: {weather.source?.provider || 'NASA POWER'} daily data; place resolved by {weather.location_provider || 'Open-Meteo'}. {weather.note}</p></>
      : <p className="summary-explainer">{weather.message || 'No weather observations were available for this claim.'}</p>}
  </section>
}

export default function AdminClaims() {
  const [claims, setClaims] = useState([])
  const [selected, setSelected] = useState(null)
  const [reportLoading, setReportLoading] = useState(false)
  const [reportError, setReportError] = useState('')
  const [decisionMessage, setDecisionMessage] = useState('')
  const [decisionError, setDecisionError] = useState('')
  const [decisionLoading, setDecisionLoading] = useState(false)
  const [error, setError] = useState('')
  const [lastChecked, setLastChecked] = useState(new Date())
  const reload = useCallback(async () => {
    try { setClaims(await fetchAdminClaims()); setLastChecked(new Date()); setError('') }
    catch (e) { setError(e.message) }
  }, [])
  useEffect(() => { reload(); const timer = window.setInterval(reload, 15000); return () => window.clearInterval(timer) }, [reload])

  async function openClaim(id) {
    setSelected(null); setReportError(''); setDecisionMessage(''); setDecisionError(''); setReportLoading(true)
    try {
      const detail = await fetchAdminClaim(id)
      const withReport = detail.report ? detail : await generateClaimReport(id)
      setSelected(withReport)
    } catch (e) { setSelected(await fetchAdminClaim(id).catch(() => null)); setReportError(e.message) }
    finally { setReportLoading(false); reload() }
  }
  async function submitDecision(status) {
    if (!selected) return
    if (decisionMessage.trim().length < 12) {
      setDecisionError('Please enter a reason of at least 12 characters. The claimant will see this message.')
      return
    }
    setDecisionLoading(true); setError('')
    try { const result = await decideClaim(selected.id, status, decisionMessage); setSelected(result); setDecisionMessage(''); setDecisionError(''); await reload() }
    catch (e) { setDecisionError(e.message) }
    finally { setDecisionLoading(false) }
  }

  async function retryReport() {
    if (!selected) return
    setReportLoading(true)
    setReportError('')
    try { setSelected(await generateClaimReport(selected.id, { refresh: true })) }
    catch (e) { setReportError(e.message) }
    finally { setReportLoading(false) }
  }

  const pending = claims.filter((claim) => claim.status === 'submitted').length
  return <main className="page-content admin-page">
    <section className="admin-hero"><div><p className="section-kicker">AgriRisk operations · claims desk</p><h1>Claims review</h1><p>Review submitted evidence, consult the policy grounded report, and record a reasoned decision for the claimant.</p></div><div className="admin-live-card"><span className="live-pulse"/><strong>Live queue</strong><span>Refreshes every 15 seconds</span><small>Last check {lastChecked.toLocaleTimeString()}</small></div></section>
    <div className="admin-metrics"><article className="panel"><span>Awaiting review</span><strong>{pending}</strong></article><article className="panel"><span>Accepted</span><strong>{claims.filter((claim) => claim.status === 'accepted').length}</strong></article><article className="panel"><span>Rejected</span><strong>{claims.filter((claim) => claim.status === 'rejected').length}</strong></article></div>
    {error && <p className="context-error" role="alert">{error}</p>}
    <div className="admin-workspace"><section className="panel admin-queue"><div className="panel-heading"><div><p className="section-kicker">Incoming notifications</p><h2>Claim queue</h2></div><span className="queue-count">{pending} new</span></div>
      {!claims.length ? <p className="context-empty">No claims have been submitted.</p> : claims.map((claim) => <button className={`queue-item ${selected?.id === claim.id ? 'is-selected' : ''}`} key={claim.id} type="button" onClick={() => openClaim(claim.id)}><span className="queue-avatar">{claim.user_name.slice(0, 1).toUpperCase()}</span><span className="queue-item-main"><strong>{claim.user_name}</strong><small>{claim.assessment_inputs.crop || 'Crop'} · {claim.assessment_inputs.district || claim.assessment_inputs.state || 'Location pending'}</small><small>{new Date(claim.created_at).toLocaleString()}</small></span><span className={`claim-status status-${claim.status}`}>{claim.status === 'submitted' ? 'New' : claim.status}</span></button>)}
    </section>
    <section className="panel review-panel"><div className="panel-heading"><div><p className="section-kicker">Claim file</p><h2>{selected ? `Review #${selected.id}` : 'Select a claim'}</h2></div>{reportLoading && <span className="context-loading">Building evidence report…</span>}</div>
      {!selected && !reportLoading && <p className="context-empty">Choose a claimant to load their submitted details and generate the RAG policy report.</p>}
      {selected && <><ClaimReviewSummary claim={selected} /><ClaimWeatherContext weather={selected.weather_context} />
        <PolicyRecommendation recommendation={selected.report} isLoading={reportLoading} error={reportError} onRetry={retryReport} onRegenerate={selected.status === 'submitted' ? retryReport : undefined} />
        {selected.status === 'submitted' ? <div className="decision-box"><label className="form-field"><span className="form-label">Your decision and reason</span><textarea rows="4" minLength="12" maxLength="1500" value={decisionMessage} onChange={(e) => { setDecisionMessage(e.target.value); setDecisionError('') }} placeholder="Explain why you are accepting or rejecting this claim. This message will be shown to the claimant." /></label><div className="decision-actions"><button className="decision-reject" type="button" disabled={decisionLoading || !selected.report} onClick={() => submitDecision('rejected')}>Reject claim</button><button className="submit-button" type="button" disabled={decisionLoading || !selected.report} onClick={() => submitDecision('accepted')}>Accept claim <span aria-hidden="true">→</span></button></div>{!selected.report && <p className="decision-blocked"><strong>Decision unavailable yet.</strong> First configure the report service and generate the policy report above. The buttons will turn on when it is ready.</p>}<p className="field-help">Enter at least 12 characters. This reason will be shown to the claimant. The language model does not decide the claim.{decisionError && <span className='decision-error' role='alert'>{decisionError}</span>}</p></div> : <div className="decision-notice"><strong>Decision recorded: {selected.status}</strong><p>{selected.decision_message}</p></div>}</>}
    </section></div>
  </main>
}
