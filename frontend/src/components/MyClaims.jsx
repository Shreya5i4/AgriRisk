import { useEffect, useState } from 'react'
import { fetchMyClaims } from '../services/claimApi.js'

function ClaimCard({ claim }) {
  const status = claim.status
  const title = [claim.assessment_inputs.crop, claim.assessment_inputs.loss_type?.replaceAll('_', ' ')].filter(Boolean).join(' · ')
  return <article className="claim-card panel">
    <div className="claim-card-top"><div><p className="section-kicker">Claim #{claim.id} · {new Date(claim.created_at).toLocaleString()}</p><h2>{title || 'Crop insurance claim'}</h2><p>{[claim.assessment_inputs.district, claim.assessment_inputs.state].filter(Boolean).join(', ') || 'Location not provided'}</p></div><span className={`claim-status status-${status}`}>{status === 'submitted' ? 'In review' : status}</span></div>
    {status === 'submitted' ? <p className="claim-live-note"><span className="live-pulse" /> Your claim is with the review team. This page checks for updates every 15 seconds.</p> : <div className="decision-notice"><strong>{status === 'accepted' ? 'Claim accepted' : 'Claim rejected'}</strong><p><b>Review team’s reason:</b> {claim.decision_message || 'No reason was provided.'}</p><small>Decision recorded {claim.decided_at ? new Date(claim.decided_at).toLocaleString() : ''}</small></div>}
    <p className="claim-estimate">Assessment estimate: {claim.assessment_result.estimated_amount_inr == null ? 'Not available from submitted verified inputs' : `₹${Number(claim.assessment_result.estimated_amount_inr).toLocaleString('en-IN')}`} <small>· indicative calculation, not settlement</small></p>
  </article>
}

export default function MyClaims() {
  const [claims, setClaims] = useState([])
  const [error, setError] = useState('')
  const [lastChecked, setLastChecked] = useState(new Date())
  useEffect(() => {
    let mounted = true
    const load = () => fetchMyClaims().then((value) => { if (mounted) { setClaims(value); setError(''); setLastChecked(new Date()) } }).catch((e) => { if (mounted) setError(e.message) })
    load()
    const timer = window.setInterval(load, 15000)
    return () => { mounted = false; window.clearInterval(timer) }
  }, [])
  return <main className="page-content claims-page"><section className="page-heading"><div><p className="section-kicker">Your insurance activity</p><h1>My claims</h1><p className="page-intro">Track submitted claims and read the review decision and its explanation here.</p></div><span className="live-indicator"><span className="live-pulse" />Live · checked {lastChecked.toLocaleTimeString()}</span></section>
    {error && <p className="context-error" role="alert">{error}</p>}
    {!claims.length && !error ? <section className="panel claims-empty"><span className="empty-field-icon">✳</span><h2>No claims submitted yet</h2><p>Your claim submissions and review updates will appear here.</p></section> : <div className="claims-list">{claims.map((claim) => <ClaimCard key={claim.id} claim={claim} />)}</div>}
  </main>
}
