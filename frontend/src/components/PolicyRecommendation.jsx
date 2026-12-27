export default function PolicyRecommendation({ recommendation, isLoading, error, onRetry, onRegenerate }) {
  const message = error?.toLowerCase() ?? ''
  const needsGroqKey = message.includes('groq is not configured') || message.includes('set groq_api_key')
  const isGroqError = message.includes('groq')
  const needsPolicyIndex = message.includes('passage') || message.includes('index') || message.includes('document')
  const title = needsGroqKey ? 'Report setup required' : isGroqError ? 'Groq unavailable' : needsPolicyIndex ? 'Policy documents unavailable' : 'Report unavailable'
  const explanation = needsGroqKey
    ? 'Add your Groq API key as GROQ_API_KEY in backend/.env, restart the backend, then retry this report.'
    : isGroqError
    ? error
    : needsPolicyIndex
      ? 'The policy document index is missing or unavailable. Ask the project administrator to build or restore it, then retry.'
      : 'Check the backend connection and retry the report.'

  return (
    <section className="policy-recommendation panel" aria-labelledby="recommendation-title" aria-live="polite">
      <div className="panel-heading">
        <div><p className="section-kicker">Administrator review aid</p><h2 id="recommendation-title">Policy review report</h2></div>
        <div className="policy-heading-actions">
          {isLoading && <span className="context-loading">Preparing report…</span>}
          {recommendation && onRegenerate && <button className="report-refresh-button" type="button" onClick={onRegenerate} disabled={isLoading}>Regenerate in plain language</button>}
        </div>
      </div>
      {error && <div className="report-setup-alert" role="alert"><span className="report-alert-icon" aria-hidden="true">!</span><div><strong>{title}</strong><p>{explanation}</p>{onRetry && <button type="button" onClick={onRetry} disabled={isLoading}>Retry report</button>}<details><summary>Technical detail</summary><code>{error}</code></details></div></div>}
      {!recommendation && !error && !isLoading && <p className="context-empty">Open a claim to create a report from relevant policy documents.</p>}
        {recommendation && <><div className="recommendation-answer">{recommendation.answer}</div><div className="policy-list">{recommendation.sources.map((source, index) => <article className="policy-reference" key={`${source.source}-${source.page}-${index}`}><div className="policy-reference-heading"><span>{source.source}</span><span>Page {source.page}</span></div><p>{source.content}</p></article>)}</div><p className="context-note">This report supports review. Verify eligibility and evidence against official records before deciding.</p></>}
    </section>
  )
}
