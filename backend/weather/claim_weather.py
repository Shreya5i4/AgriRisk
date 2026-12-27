from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from weather.location_service import resolve_location
from weather.weather_service import SUMMARY_PARAMETERS, WeatherService


def get_claim_weather_context(
    inputs: dict[str, Any],
    *,
    location_resolver=resolve_location,
    weather_service_factory=WeatherService,
) -> dict[str, Any]:
    """Fetch optional NASA POWER context for the claim's district and incident."""
    district = inputs.get("district")
    state = inputs.get("state")
    event_date = inputs.get("event_date")
    if not district or not state or not event_date:
        return {
            "status": "unavailable",
            "message": "Weather context needs a claim district, state, and incident date.",
        }

    try:
        incident_day = date.fromisoformat(str(event_date))
        location = location_resolver(str(state), str(district))
        start = incident_day - timedelta(days=7)
        end = incident_day + timedelta(days=7)
        observations = weather_service_factory().get_weather(
            latitude=float(location["latitude"]),
            longitude=float(location["longitude"]),
            start_date=start,
            end_date=end,
            parameters=SUMMARY_PARAMETERS.values(),
        )
    except Exception:
        return {
            "status": "unavailable",
            "place": f"{district}, {state}",
            "message": "Weather could not be resolved for this claim location and period.",
        }

    return {
        "status": "available",
        "place": f"{location['name']}, {location['state']}, {location['country']}",
        "location": {
            "latitude": observations["location"]["latitude"],
            "longitude": observations["location"]["longitude"],
        },
        "period": observations["period"],
        "summary": observations["summary"],
        "coverage": observations["coverage"],
        "source": observations["source"],
        "location_provider": "Open-Meteo Geocoding API",
        "note": "NASA POWER weather is environmental context only; it does not prove crop damage or policy eligibility.",
    }
