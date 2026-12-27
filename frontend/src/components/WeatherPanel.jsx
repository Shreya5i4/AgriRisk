import { useState } from 'react'
import { fetchWeatherSummary } from '../services/weatherApi.js'

const climateMeasures = [
  ['avg_temperature', 'Average temperature', '°C', 'T2M'],
  ['min_temperature', 'Minimum temperature', '°C', 'T2M_MIN'],
  ['max_temperature', 'Maximum temperature', '°C', 'T2M_MAX'],
  ['total_precipitation', 'Total precipitation', 'mm', 'PRECTOTCORR'],
  ['avg_humidity', 'Average relative humidity', '%', 'RH2M'],
  ['avg_wind_speed', 'Average wind speed', 'm/s', 'WS2M'],
  ['avg_solar_radiation', 'Average solar radiation', 'MJ/m²/day', 'ALLSKY_SFC_SW_DWN'],
  ['avg_root_zone_soil_wetness', 'Root-zone soil wetness', 'fraction', 'GWETROOT'],
]

function formatMeasure(value, unit) {
  if (value == null || !Number.isFinite(value)) return 'Unavailable'
  return `${new Intl.NumberFormat('en-IN', { maximumFractionDigits: 2 }).format(value)} ${unit}`
}

export default function WeatherPanel({ initialResult = null, onWeatherLoaded = () => {} }) {
  const [form, setForm] = useState(() => initialResult ? {
    place_name: initialResult.location.name || '',
    state: initialResult.location.state || '',
    start_date: initialResult.period.start,
    end_date: initialResult.period.end,
  } : { place_name: '', state: '', start_date: '', end_date: '' })
  const [weather, setWeather] = useState(initialResult)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  function update(event) {
    setForm((current) => ({ ...current, [event.target.name]: event.target.value }))
  }

  async function submit(event) {
    event.preventDefault()
    setError('')
    setWeather(null)
    onWeatherLoaded(null)
    setLoading(true)
    try {
      const result = await fetchWeatherSummary({
        place_name: form.place_name.trim(),
        state: form.state.trim(),
        start_date: form.start_date,
        end_date: form.end_date,
      })
      setWeather(result)
      onWeatherLoaded(result)
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Weather data is unavailable.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <section className="weather-panel panel" id="weather" aria-labelledby="weather-title">
      <div className="panel-heading">
        <div>
          <p className="section-kicker">NASA POWER · historical observations</p>
          <h2 id="weather-title">Weather context</h2>
        </div>
        <span className="weather-icon" aria-hidden="true">☀</span>
      </div>
      <p className="weather-intro">Choose a place in India and a period to review temperature, rainfall, and other available conditions. This context does not verify a claim or establish a covered peril.</p>
      <form className="weather-form" onSubmit={submit}>
        <label className="form-field" htmlFor="weather-place">
          <span className="form-label">Place or district</span>
          <input id="weather-place" name="place_name" type="text" maxLength="120" placeholder="e.g. Hyderabad" value={form.place_name} onChange={update} required />
        </label>
        <label className="form-field" htmlFor="weather-state">
          <span className="form-label">State</span>
          <input id="weather-state" name="state" type="text" maxLength="120" placeholder="e.g. Telangana" value={form.state} onChange={update} required />
        </label>
        <label className="form-field" htmlFor="weather-start">
          <span className="form-label">From</span>
          <input id="weather-start" name="start_date" type="date" value={form.start_date} onChange={update} required />
        </label>
        <label className="form-field" htmlFor="weather-end">
          <span className="form-label">To</span>
          <input id="weather-end" name="end_date" type="date" value={form.end_date} onChange={update} required />
        </label>
        <button className="weather-submit" type="submit" disabled={loading}>
          {loading ? 'Loading observations…' : 'Get weather context'}
          {!loading && <span aria-hidden="true">→</span>}
        </button>
      </form>
      {error && <p className="form-error" role="alert">{error}</p>}
      {weather && (
        <div className="weather-results" aria-live="polite">
          <div className="weather-result-heading">
            <div><span className="section-kicker">Observed period</span><strong>{weather.period.start} — {weather.period.end}</strong></div>
            <span>{weather.location.name}, {weather.location.state} · {weather.location.latitude}, {weather.location.longitude}</span>
          </div>
          <dl className="weather-metrics">
            {climateMeasures.map(([key, label, unit, parameter]) => (
              <div className="weather-metric" key={key}>
                <dt>{label}</dt>
                <dd>{formatMeasure(weather.summary[key], unit)}</dd>
                <small>{weather.coverage?.[parameter]?.valid_days ?? 0} valid days</small>
              </div>
            ))}
          </dl>
          <p className="context-note">Weather source: NASA POWER daily data. Place resolved by Open-Meteo. Recent periods may contain unavailable observations.</p>
        </div>
      )}
    </section>
  )
}
