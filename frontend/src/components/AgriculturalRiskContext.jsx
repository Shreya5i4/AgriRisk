function formatNumber(value) {
  if (value == null || !Number.isFinite(value)) return 'Not available'
  return new Intl.NumberFormat('en-IN', { maximumFractionDigits: 2 }).format(value)
}

function ContextMetric({ label, value }) {
  return (
    <div className="context-metric">
      <dt>{label}</dt>
      <dd>{value}</dd>
    </div>
  )
}

export default function AgriculturalRiskContext({ context, isLoading, error }) {
  const apy = context?.apy_context
  const model = context?.ml_context

  return (
    <section className="risk-context-panel panel" aria-labelledby="risk-context-title" aria-live="polite">
      <div className="panel-heading context-heading">
        <div>
          <p className="section-kicker">Historical crop data · model context</p>
          <h2 id="risk-context-title">🌾 Agricultural Risk Context</h2>
        </div>
        {isLoading && <span className="context-loading">Loading context…</span>}
      </div>

      {error && <p className="context-error" role="status">{error}</p>}

      {!context && !error && !isLoading && (
        <p className="context-empty">Enter the crop and location details plus a separate production-context area in the form, then submit to load APY history and the production model context.</p>
      )}

      {context && (
        <>
          <p className="context-disclaimer">Historical APY data — not official PMFBY claim data.</p>

          <div className="context-subsection">
            <div className="context-subheading">
              <h3>Historical APY Data</h3>
              {apy?.matched && <span>{apy.record_count} records</span>}
            </div>
            {!apy?.available ? (
              <p className="context-error">Historical APY data is temporarily unavailable.</p>
            ) : !apy?.matched ? (
              <p className="context-empty">{apy?.message || 'No historical APY records matched the selected inputs.'}</p>
            ) : (
              <dl className="context-metrics">
                <ContextMetric label="Historical years" value={apy.available_years?.join(', ') || 'Not available'} />
                <ContextMetric label="Average production" value={formatNumber(apy.average_production)} />
                <ContextMetric label="Average yield" value={formatNumber(apy.average_yield)} />
                <ContextMetric label="Latest production" value={formatNumber(apy.latest_production)} />
                <ContextMetric label="Latest yield" value={formatNumber(apy.latest_yield)} />
                <ContextMetric label="Latest record year" value={apy.latest_year ?? 'Not available'} />
              </dl>
            )}
          </div>

          <div className="context-subsection model-context">
            <div className="context-subheading">
              <h3>ML Production Prediction</h3>
              {model?.model_name && <span>{model.model_name}</span>}
            </div>
            {model?.prediction_available ? (
              <dl className="context-metrics prediction-metric">
                <ContextMetric label="Predicted Production" value={formatNumber(model.predicted_production)} />
              </dl>
            ) : (
              <p className="context-empty">Production prediction unavailable for the selected combination.{model?.reason ? ` ${model.reason}` : ''}</p>
            )}
            <p className="context-note">Model prediction is production context only. It is not an insurance claim prediction.</p>
          </div>

          <ul className="context-boundaries">
            {(context.data_disclaimer || []).map((disclaimer) => <li key={disclaimer}>{disclaimer}</li>)}
          </ul>
        </>
      )}
    </section>
  )
}
