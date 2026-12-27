import { useEffect, useMemo, useState } from 'react'
import WeatherPanel from './WeatherPanel.jsx'
import { fetchDashboardStatus } from '../services/weatherApi.js'
import { fetchAdminClaims, fetchMyClaims } from '../services/claimApi.js'

const statusTone = { ready: 'capability-ready', 'needs setup': 'capability-setup' }
const dateText = new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })

function ClaimActivity({ claim, isAdmin, onClick }) {
  const inputs = claim.assessment_inputs
  const status = claim.status === 'submitted' ? (isAdmin ? 'Awaiting review' : 'In review') : claim.status
  const location = [inputs.district, inputs.state].filter(Boolean).join(', ')
  return <button className="home-claim-row" type="button" onClick={onClick} aria-label={`Open ${inputs.crop || 'crop'} claim, ${status}`}>
    <span className="home-claim-icon" aria-hidden="true">{(inputs.crop || 'C').slice(0, 1).toUpperCase()}</span>
    <div className="home-claim-main"><strong>{inputs.crop || 'Crop claim'} <span>·</span> {inputs.loss_type?.replaceAll('_', ' ') || 'Insurance claim'}</strong><small>{isAdmin ? claim.user_name : location || 'Location not provided'} · {dateText.format(new Date(claim.created_at))}</small></div>
    <span className={`home-claim-status status-${claim.status}`}>{status}</span>
    <span className="home-row-arrow" aria-hidden="true">→</span>
  </button>
}

export default function Dashboard({ user, isAdmin = false, onOpenAssessment, onOpenClaims, weatherContext, onWeatherLoaded }) {
  const [capabilities, setCapabilities] = useState(null)
  const [capabilityError, setCapabilityError] = useState('')
  const [claims, setClaims] = useState([])
  const [claimError, setClaimError] = useState('')
  const [lastUpdated, setLastUpdated] = useState(new Date())
  const [activityFilter, setActivityFilter] = useState('all')
  const [refreshKey, setRefreshKey] = useState(0)
  const firstName = user.full_name.trim().split(/\s+/)[0]
  const hour = new Date().getHours()
  const greeting = hour < 12 ? 'Good morning' : hour < 17 ? 'Good afternoon' : 'Good evening'

  useEffect(() => {
    fetchDashboardStatus()
      .then((result) => setCapabilities(result.capabilities))
      .catch((error) => setCapabilityError(error instanceof Error ? error.message : 'Service status is unavailable.'))
  }, [])

  useEffect(() => {
    let mounted = true
    const loadClaims = async () => {
      try {
        const list = isAdmin ? await fetchAdminClaims() : await fetchMyClaims()
        if (mounted) { setClaims(list); setClaimError(''); setLastUpdated(new Date()) }
      } catch (error) {
        if (mounted) setClaimError(error instanceof Error ? error.message : 'Claim activity is unavailable.')
      }
    }
    loadClaims()
    const timer = window.setInterval(loadClaims, 15000)
    return () => { mounted = false; window.clearInterval(timer) }
  }, [isAdmin, refreshKey])

  const counts = useMemo(() => ({
    total: claims.length,
    pending: claims.filter((claim) => claim.status === 'submitted').length,
    completed: claims.filter((claim) => claim.status === 'accepted' || claim.status === 'rejected').length,
  }), [claims])
  const recentClaims = claims.slice(0, 4)
  const filteredClaims = recentClaims.filter((claim) => activityFilter === 'all' || (activityFilter === 'review' ? claim.status === 'submitted' : claim.status === 'accepted' || claim.status === 'rejected'))
  const stats = isAdmin
    ? [{ label: 'New submissions', value: counts.pending, detail: 'Awaiting first review', icon: '↗' }, { label: 'Claims handled', value: counts.completed, detail: 'Final decisions recorded', icon: '✓' }, { label: 'Total claims', value: counts.total, detail: 'In the review system', icon: '▤' }]
    : [{ label: 'My claims', value: counts.total, detail: 'All submitted claims', icon: '▤' }, { label: 'In review', value: counts.pending, detail: 'Being checked by the team', icon: '◷' }, { label: 'Decisions', value: counts.completed, detail: 'Review completed', icon: '✓' }]

  return <main className="dashboard-page page-content">
    <section className={`dashboard-hero ${isAdmin ? 'dashboard-hero-admin' : ''}`}>
      <div className="dashboard-hero-copy">
        <p className="hero-eyebrow"><span className="hero-eyebrow-dot" />{isAdmin ? 'AGRIRISK · CLAIMS OPERATIONS' : 'AGRIRISK · CROP INSURANCE'}</p>
        <h1>{greeting}, {firstName}</h1>
        <p>{isAdmin ? 'A clear view of incoming claims, review activity, and decisions.' : 'Your crop insurance activity, all in one place.'}</p>
        <div className="dashboard-hero-actions"><button className="dashboard-primary-action" type="button" onClick={onOpenAssessment}>{isAdmin ? 'Go to review queue' : 'Start a new claim'} <span aria-hidden="true">→</span></button>{onOpenClaims && <button className="dashboard-secondary-action" type="button" onClick={onOpenClaims}>View my claims</button>}</div>
      </div>
      <div className="hero-orbit-art" aria-hidden="true"><span className="hero-orbit-ring ring-one"/><span className="hero-orbit-ring ring-two"/><span className="hero-art-sun"/><span className="hero-art-field field-one"/><span className="hero-art-field field-two"/><span className="hero-art-field field-three"/><span className="hero-art-stem stem-a"/><span className="hero-art-stem stem-b"/><span className="hero-art-stem stem-c"/></div>
      <div className="hero-date-card"><span className="hero-date-icon">✳</span><div><strong>{dateText.format(new Date())}</strong><small>{isAdmin ? 'Queue monitoring active' : 'Your workspace is up to date'}</small></div><span className="hero-live-dot" title="Refreshes automatically"/></div>
    </section>

    <section className="home-stats-grid" aria-label={isAdmin ? 'Claims overview' : 'My claim overview'}>
      {stats.map((stat, index) => <button type="button" onClick={isAdmin ? onOpenAssessment : onOpenClaims} className={`home-stat-card stat-card-${index + 1}`} key={stat.label}><span className="home-stat-icon">{stat.icon}</span><div className="home-stat-copy"><span>{stat.label}</span><strong>{stat.value}</strong><small>{stat.detail}</small></div><span className="home-stat-accent"/><span className="home-stat-hint">Open details →</span></button>)}
    </section>

    <div className="home-dashboard-grid">
      <section className="panel home-activity-panel">
        <div className="home-panel-heading"><div><p className="section-kicker">RECENT ACTIVITY</p><h2>{isAdmin ? 'Latest claim submissions' : 'Your recent claims'}</h2></div><div className="home-heading-actions"><span className="home-update-label"><span className="home-update-dot"/>Updated {lastUpdated.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span><button className="home-refresh-button" type="button" onClick={() => setRefreshKey((value) => value + 1)} aria-label="Refresh claim activity" title="Refresh now">↻</button></div></div>
        {claimError && <p className="context-error" role="status">{claimError}</p>}
        {claims.length > 0 && <div className="home-activity-filters" role="group" aria-label="Filter claim activity">{[['all', 'All'], ['review', 'In review'], ['decided', 'Decided']].map(([key, label]) => <button type="button" key={key} className={activityFilter === key ? 'is-active' : ''} aria-pressed={activityFilter === key} onClick={() => setActivityFilter(key)}>{label}</button>)}</div>}
        {!claims.length && !claimError ? <div className="home-activity-empty"><span className="empty-field-icon">✳</span><strong>{isAdmin ? 'No claims in the queue yet' : 'You haven’t submitted a claim yet'}</strong><p>{isAdmin ? 'New submissions will appear here automatically.' : 'When you submit a claim, you can follow its progress here.'}</p><button className="home-inline-link" type="button" onClick={onOpenAssessment}>{isAdmin ? 'Open review queue' : 'Submit your first claim'} <span aria-hidden="true">→</span></button></div> : <div className="home-claim-list">{filteredClaims.length ? filteredClaims.map((claim) => <ClaimActivity claim={claim} isAdmin={isAdmin} key={claim.id} onClick={isAdmin ? onOpenAssessment : onOpenClaims}/>) : <p className="home-filter-empty">No {activityFilter === 'review' ? 'claims are' : 'decisions are'} in this view yet.</p>}</div>}
        {(claims.length > 0) && <button className="home-inline-link home-view-all" type="button" onClick={isAdmin ? onOpenAssessment : onOpenClaims}>{isAdmin ? 'Review all claims' : 'View all my claims'} <span aria-hidden="true">→</span></button>}
      </section>

      <aside className="home-next-step panel"><div className="next-step-illustration" aria-hidden="true"><span className="next-step-sun"/><span className="next-step-hill"/><span className="next-step-row row-a"/><span className="next-step-row row-b"/><span className="next-step-leaf">✳</span></div><div className="next-step-content"><p className="section-kicker">{isAdmin ? 'REVIEW WORKFLOW' : 'NEED HELP GETTING STARTED?'}</p><h2>{isAdmin ? 'Review each claim with care.' : 'A simple path through your claim.'}</h2><p>{isAdmin ? 'Open a submission to see the claimant’s details, assessment, and policy review report.' : 'Tell us where and when the crop was affected. Your claim status and the review decision will appear here.'}</p><button type="button" onClick={onOpenAssessment}>{isAdmin ? 'Open review queue' : 'Submit a claim'} <span aria-hidden="true">→</span></button></div></aside>
    </div>

    <section className="home-tools-section"><div className="home-tools-heading"><div><p className="section-kicker">WORKSPACE SERVICES</p><h2>Tools and service status</h2></div><span>Some features need local setup</span></div>{capabilityError && <p className="context-error" role="status">{capabilityError}</p>}{!capabilities && !capabilityError && <p className="dashboard-loading">Checking services…</p>}{capabilities && <div className="capability-grid">{capabilities.map((capability, index) => <article className="capability-card panel" key={capability.name}><div className="capability-card-top"><span className="capability-index">0{index + 1}</span><span className={`capability-state ${statusTone[capability.status] || ''}`}><span className="capability-dot"/>{capability.status}</span></div><h3>{capability.name}</h3><p>{capability.detail}</p></article>)}</div>}</section>

    <section className="dashboard-workspace" aria-label="Weather context and crop conditions"><div className="dashboard-workspace-main"><WeatherPanel initialResult={weatherContext} onWeatherLoaded={onWeatherLoaded}/></div><aside className="dashboard-side panel"><p className="section-kicker">A NOTE ON YOUR CLAIM</p><h2>Context helps. Official records decide.</h2><div className="dashboard-guidance-item"><span>01</span><p>Weather summaries and APY history provide context; they do not prove crop damage or policy eligibility.</p></div><div className="dashboard-guidance-item"><span>02</span><p>Policy reports cite source passages to support the administrator’s review.</p></div></aside></section>
    <p className="dashboard-privacy-note">Claim details are saved securely in this application for review. Claim decisions are made by an administrator.</p>
  </main>
}
