import { useEffect, useState } from 'react'
import AuthPage from './components/AuthPage.jsx'
import AssessmentForm from './components/AssessmentForm.jsx'
import Dashboard from './components/Dashboard.jsx'
import MyClaims from './components/MyClaims.jsx'
import AdminClaims from './components/AdminClaims.jsx'
import { getCurrentUser, signIn, signOut, signUp } from './services/authApi.js'
import { submitClaim } from './services/claimApi.js'

export default function App() {
  const [user, setUser] = useState(null)
  const [authLoading, setAuthLoading] = useState(true)
  const [authError, setAuthError] = useState('')
  const [activePage, setActivePage] = useState('dashboard')
  const [apiStatus, setApiStatus] = useState('Checking')
  const [requestError, setRequestError] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [weatherContext, setWeatherContext] = useState(null)

  useEffect(() => {
    getCurrentUser()
      .then(setUser)
      .catch((error) => setAuthError(error instanceof Error ? error.message : 'Account service is unavailable.'))
      .finally(() => setAuthLoading(false))
    fetch('/api/health')
      .then((response) => { if (!response.ok) throw new Error(); return response.json() })
      .then((data) => setApiStatus(data.status === 'ok' ? 'Connected' : 'Unavailable'))
      .catch(() => setApiStatus('Unavailable'))
  }, [])

  async function handleLogin(email, password) {
    const currentUser = await signIn(email, password)
    setUser(currentUser)
    setAuthError('')
    return currentUser
  }

  async function handleRegister(fullName, email, password) {
    const currentUser = await signUp(fullName, email, password)
    setUser(currentUser)
    setAuthError('')
    return currentUser
  }

  async function handleLogout() {
    try {
      await signOut()
      setUser(null)
      setAuthError('')
      setActivePage('dashboard')
      setWeatherContext(null)
    } catch {
      setAuthError('Could not end the session. Check the API connection and try again.')
    }
  }

  async function handleClaimSubmit(assessment) {
    if (isSubmitting) return
    setIsSubmitting(true)
    setRequestError('')
    try {
      await submitClaim({ assessment })
      setActivePage('my-claims')
    } catch (error) {
      setRequestError(error instanceof Error ? error.message : 'Could not submit your claim. Please try again.')
    } finally {
      setIsSubmitting(false)
    }
  }

  if (authLoading) return <main className="auth-loading"><img className="brand-logo" src="/agririsk-mark.svg" alt=""/><p>Opening your AgriRisk workspace…</p></main>
  if (!user) return <AuthPage onLogin={handleLogin} onRegister={handleRegister} serverError={authError} />

  const isAdmin = user.role === 'admin'
  return (
    <div className="app-shell">
      <header className="site-header">
        <a className="brand" href="/" aria-label="AgriRisk home">
          <img className="brand-logo" src="/agririsk-mark.svg" alt="" />
          <span className="brand-lockup"><span className="brand-name">AgriRisk</span><small>Crop insurance services</small></span>
        </a>
        <nav className="primary-nav" aria-label="Primary navigation">
          <button className={`nav-link ${activePage === 'dashboard' ? 'is-current' : ''}`} type="button" onClick={() => setActivePage('dashboard')}>Dashboard</button>
          {isAdmin
            ? <button className={`nav-link ${activePage === 'admin-claims' ? 'is-current' : ''}`} type="button" onClick={() => setActivePage('admin-claims')}>Review queue <span className="nav-live-dot" /></button>
            : <><button className={`nav-link ${activePage === 'submit-claim' ? 'is-current' : ''}`} type="button" onClick={() => setActivePage('submit-claim')}>Submit a claim</button><button className={`nav-link ${activePage === 'my-claims' ? 'is-current' : ''}`} type="button" onClick={() => setActivePage('my-claims')}>My claims</button></>}
        </nav>
        <div className="header-account">
          <span className="api-status" aria-live="polite"><span className={`api-dot ${apiStatus === 'Connected' ? 'is-connected' : ''}`} />{apiStatus}</span>
          <span className="header-user" title={user.email}><span className="account-avatar">{user.full_name.trim().charAt(0).toUpperCase()}</span><span className="account-details"><strong>{user.full_name}</strong><small>{isAdmin ? 'Administrator' : 'Policyholder'}</small></span></span>
          <button className="logout-button" type="button" onClick={handleLogout}>Sign out</button>
        </div>
      </header>
      {authError && <p className="header-auth-error" role="status">{authError}</p>}

      {activePage === 'dashboard' ? <Dashboard
        user={user}
        isAdmin={isAdmin}
        weatherContext={weatherContext}
        onWeatherLoaded={setWeatherContext}
        onOpenAssessment={() => setActivePage(isAdmin ? 'admin-claims' : 'submit-claim')}
        onOpenClaims={isAdmin ? undefined : () => setActivePage('my-claims')}
      /> : isAdmin ? <AdminClaims /> : activePage === 'my-claims' ? <MyClaims /> : (
        <main id="submit-claim" className="page-content claim-entry-page">
          <section className="page-heading claim-page-heading">
            <div><p className="section-kicker">Claim service · New submission</p><h1>Submit a crop insurance claim</h1><p className="page-intro">Complete the details below. You can submit without knowing policy calculations; the review team will verify those records.</p></div>
          </section>
          <AssessmentForm onSubmit={handleClaimSubmit} isSubmitting={isSubmitting} error={requestError} />
        </main>
      )}

      <footer className="site-footer"><span>AgriRisk · Crop insurance services</span><span>Claim decisions are reviewed by an administrator.</span></footer>
    </div>
  )
}
