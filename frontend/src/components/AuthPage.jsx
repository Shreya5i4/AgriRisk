import { useState } from 'react'

export default function AuthPage({ onLogin, onRegister, serverError = '' }) {
  const [mode, setMode] = useState('login')
  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)
  const registering = mode === 'register'

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    setIsSubmitting(true)
    try {
      const user = registering
        ? await onRegister(fullName, email, password)
        : await onLogin(email, password)
      if (!user) throw new Error('Authentication did not return an account.')
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Please try again.')
    } finally {
      setIsSubmitting(false)
    }
  }

  function switchMode(nextMode) {
    setMode(nextMode)
    setError('')
  }

  return (
    <main className="auth-page">
      <section className="auth-story">
        <a className="brand auth-brand" href="/" aria-label="AgriRisk home">
          <img className="brand-logo" src="/agririsk-mark.svg" alt="" />
          <span className="brand-name">AgriRisk</span>
        </a>
        <div className="auth-story-copy">
          <p className="section-kicker">Evidence for every decision</p>
          <h1>Clearer crop insurance decisions start here.</h1>
          <p>Bring crop history, policy evidence, and assessment inputs into one calm workspace.</p>
        </div>
        <div className="auth-story-foot">
          <span className="auth-orbit orbit-one" />
          <span className="auth-orbit orbit-two" />
          <div className="field-illustration" aria-hidden="true">
            <span className="field-sun" />
            <span className="field-row row-one" />
            <span className="field-row row-two" />
            <span className="field-row row-three" />
            <span className="field-stem stem-one" />
            <span className="field-stem stem-two" />
            <span className="field-stem stem-three" />
          </div>
          <p>Grounded in source documents and submitted records.</p>
        </div>
      </section>

      <section className="auth-form-side" aria-labelledby="auth-title">
        <div className="auth-mobile-brand">
          <img className="brand-logo" src="/agririsk-mark.svg" alt="" />
          <span className="brand-name">AgriRisk</span>
        </div>
        <div className="auth-card">
          <p className="section-kicker">AgriRisk workspace</p>
          <h2 id="auth-title">{registering ? 'Create your account' : 'Welcome back'}</h2>
          <p className="auth-subtitle">{registering ? 'Create a secure account to submit and track crop insurance claims.' : 'Sign in to continue to your AgriRisk workspace.'}</p>
          {serverError && <p className="form-error" role="status">{serverError}</p>}

          <div className="auth-tabs" aria-label="Account access">
            <button type="button" aria-pressed={!registering} className={!registering ? 'is-active' : ''} onClick={() => switchMode('login')}>Sign in</button>
            <button type="button" aria-pressed={registering} className={registering ? 'is-active' : ''} onClick={() => switchMode('register')}>Create account</button>
          </div>

          <form className="auth-form" onSubmit={handleSubmit}>
            {registering && (
              <label className="form-field" htmlFor="auth-name">
                <span className="form-label">Full name</span>
                <input id="auth-name" autoComplete="name" value={fullName} onChange={(event) => setFullName(event.target.value)} minLength="2" maxLength="80" required />
              </label>
            )}
            <label className="form-field" htmlFor="auth-email">
              <span className="form-label">Email address</span>
              <input id="auth-email" type="email" autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} maxLength="254" required />
            </label>
            <label className="form-field" htmlFor="auth-password">
              <span className="form-label">Password</span>
              <input id="auth-password" type="password" autoComplete={registering ? 'new-password' : 'current-password'} value={password} onChange={(event) => setPassword(event.target.value)} minLength={registering ? 12 : 1} maxLength="128" required />
              {registering && <span className="auth-hint">Use at least 12 characters. Administrator access is provisioned separately.</span>}
            </label>
            {error && <p className="form-error" role="alert">{error}</p>}
            <button className="auth-submit" type="submit" disabled={isSubmitting}>
              {isSubmitting ? 'Please wait…' : registering ? 'Create account' : 'Sign in'}
              <span aria-hidden="true">→</span>
            </button>
          </form>
          <p className="auth-security-note"><span aria-hidden="true">⌑</span> Passwords are stored as salted scrypt hashes.</p>
        </div>
        <p className="auth-legal">Assessment outputs support review. They do not replace official policy decisions.</p>
      </section>
    </main>
  )
}
