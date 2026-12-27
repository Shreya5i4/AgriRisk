from datetime import date

from fastapi import APIRouter

from app.schemas.auth import WeatherRequest, WeatherResponse
from app.services.errors import AppServiceError
from weather.location_service import LocationProviderError, LocationResolutionError, resolve_location
from weather.nasa_power_client import NASA_POWER_Error
from weather.weather_service import SUMMARY_PARAMETERS, WeatherService


router = APIRouter()


@router.post("/weather/daily", response_model=WeatherResponse)
def get_daily_weather(request: WeatherRequest) -> WeatherResponse:
    try:
        start = date.fromisoformat(request.start_date)
        end = date.fromisoformat(request.end_date)
        if start > end:
            raise AppServiceError("Start date must be on or before end date.", status_code=422, code="invalid_date_range")
        if (end - start).days > 92:
            raise AppServiceError("Choose a period of 93 days or fewer.", status_code=422, code="date_range_too_long")
        location = resolve_location(request.state, request.place_name)
        result = WeatherService().get_weather(
            latitude=float(location["latitude"]),
            longitude=float(location["longitude"]),
            start_date=start,
            end_date=end,
            parameters=SUMMARY_PARAMETERS.values(),
        )
        result["location"].update({
            "name": str(location["name"]),
            "state": str(location["state"]),
            "country": str(location["country"]),
        })
        result["source"]["geocoding"] = "Open-Meteo Geocoding API"
    except LocationResolutionError as exc:
        raise AppServiceError(str(exc), status_code=422, code="location_not_resolved") from exc
    except LocationProviderError as exc:
        raise AppServiceError(str(exc), status_code=502, code="location_provider_unavailable") from exc
    except NASA_POWER_Error as exc:
        raise AppServiceError(str(exc), status_code=502, code="weather_provider_unavailable") from exc
    except ValueError as exc:
        raise AppServiceError(str(exc), status_code=422, code="invalid_weather_request") from exc
    return WeatherResponse(**result)
