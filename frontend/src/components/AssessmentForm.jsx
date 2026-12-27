import { useState } from 'react'
import apyOptions from '../data/apy-options.json'

const lossTypes = [
  { value: 'yield_based', label: 'Crop yield loss', help: 'Lower harvest than expected' },
  { value: 'prevented_sowing', label: 'Could not sow', help: 'Weather prevented planting' },
  { value: 'localized_calamity', label: 'Local crop damage', help: 'A local event damaged the crop' },
  { value: 'post_harvest_loss', label: 'After harvest', help: 'Loss while produce was drying' },
]

const seasons = ['Kharif', 'Rabi', 'Summer', 'Whole Year', 'Autumn', 'Winter']

export default function AssessmentForm({ onSubmit, isSubmitting, error }) {
  const [values, setValues] = useState({
    state: '', district: '', crop: '', crop_year: '', season: '', loss_type: 'localized_calamity',
    peril: '', event_date: '', incident_description: '', insured_area_hectares: '',
  })

  function update(event) {
    const { name, value } = event.target
    setValues((current) => ({ ...current, [name]: value, ...(name === 'state' ? { district: '' } : {}) }))
  }

  function handleSubmit(event) {
    event.preventDefault()
    const payload = {
      loss_type: values.loss_type,
      state: values.state,
      district: values.district,
      crop: values.crop,
      crop_year: Number(values.crop_year),
      season: values.season,
      peril: values.peril.trim(),
      event_date: values.event_date,
      incident_description: values.incident_description.trim(),
    }
    if (values.insured_area_hectares !== '') payload.insured_area_hectares = Number(values.insured_area_hectares)
    onSubmit(payload)
  }

  return (
    <form className="assessment-form simple-claim-form panel" onSubmit={handleSubmit}>
      <div className="simple-form-heading">
        <div className="form-step-mark">01</div>
        <div><p className="section-kicker">Claim information</p><h2>Tell us what happened</h2><p>Share the basic crop and loss details. The review team can follow up about policy records.</p></div>
      </div>

      <fieldset className="simple-loss-types">
        <legend className="form-label">What kind of loss are you reporting?</legend>
        <div className="simple-loss-grid">
          {lossTypes.map((item) => (
            <label className={`simple-loss-option ${values.loss_type === item.value ? 'is-selected' : ''}`} key={item.value}>
              <input type="radio" name="loss_type" value={item.value} checked={values.loss_type === item.value} onChange={update} />
              <span className="simple-radio-mark" aria-hidden="true" />
              <span><strong>{item.label}</strong><small>{item.help}</small></span>
            </label>
          ))}
        </div>
      </fieldset>

      <section className="simple-form-section">
        <div className="simple-section-title"><span>1</span><div><h3>Crop and location</h3><p>Where and when was the crop insured?</p></div></div>
        <div className="field-grid simple-field-grid">
          <label className="form-field"><span className="form-label">State</span><select name="state" value={values.state} onChange={update} required><option value="">Choose a state</option>{apyOptions.states.map((state) => <option key={state} value={state}>{state}</option>)}</select></label>
          <label className="form-field"><span className="form-label">District</span><select name="district" value={values.district} onChange={update} required disabled={!values.state}><option value="">{values.state ? 'Choose a district' : 'Choose a state first'}</option>{(apyOptions.districtsByState[values.state] ?? []).map((district) => <option key={district} value={district}>{district}</option>)}</select></label>
          <label className="form-field"><span className="form-label">Crop</span><select name="crop" value={values.crop} onChange={update} required><option value="">Choose a crop</option>{apyOptions.crops.map((crop) => <option key={crop} value={crop}>{crop}</option>)}</select></label>
          <label className="form-field"><span className="form-label">Season</span><select name="season" value={values.season} onChange={update} required><option value="">Choose a season</option>{seasons.map((season) => <option key={season} value={season}>{season}</option>)}</select></label>
          <label className="form-field"><span className="form-label">Crop year</span><input name="crop_year" type="number" min="1" max="2100" step="1" placeholder="e.g. 2025" value={values.crop_year} onChange={update} required /></label>
          <label className="form-field"><span className="form-label">Insured area <small>(optional)</small></span><input name="insured_area_hectares" type="number" min="0.01" step="any" placeholder="Hectares, if known" value={values.insured_area_hectares} onChange={update} /></label>
        </div>
      </section>

      <section className="simple-form-section">
        <div className="simple-section-title"><span>2</span><div><h3>Loss details</h3><p>Tell us when the incident happened and describe the impact.</p></div></div>
        <div className="field-grid simple-field-grid">
          <label className="form-field"><span className="form-label">Incident date</span><input name="event_date" type="date" value={values.event_date} onChange={update} required /></label>
          <label className="form-field"><span className="form-label">Cause of loss</span><input name="peril" type="text" maxLength="120" placeholder="e.g. Heavy rain, drought, pest" value={values.peril} onChange={update} required /></label>
          <label className="form-field simple-description"><span className="form-label">Briefly describe the crop damage</span><textarea name="incident_description" rows="4" minLength="10" maxLength="1200" placeholder="Describe what happened and how it affected your crop." value={values.incident_description} onChange={update} required /><small>Do not include bank details or passwords.</small></label>
        </div>
      </section>

      <div className="simple-form-footer"><p><span className="info-mark">i</span> Your claim will be reviewed by an administrator. Any decision and its explanation will appear in <strong>My claims</strong>.</p><button className="submit-button" type="submit" disabled={isSubmitting}>{isSubmitting ? 'Submitting claim…' : 'Submit claim'}{!isSubmitting && <span aria-hidden="true">→</span>}</button></div>
      {error && <div className="form-error" role="alert">{error}</div>}
    </form>
  )
}
