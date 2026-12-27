from __future__ import annotations

import math
from typing import Any

import requests


GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"


class LocationResolutionError(RuntimeError):
    """A place name could not be resolved safely to one Indian location."""


class LocationProviderError(RuntimeError):
    """The geocoding service could not be reached or returned invalid data."""


def _normalize_name(value: str) -> str:
    return " ".join(value.strip().casefold().replace("&", "and").split())


def _same_state(requested: str, returned: str) -> bool:
    requested_name = _normalize_name(requested)
    returned_name = _normalize_name(returned)
    aliases = {
        "andaman and nicobar island": "andaman and nicobar islands",
    }
    return aliases.get(requested_name, requested_name) == aliases.get(returned_name, returned_name)


def resolve_location(
    state: str,
    district: str,
    *,
    session: requests.Session | Any | None = None,
) -> dict[str, str | float]:
    """Resolve a district/place within a state using Open-Meteo's geocoder.

    Results are constrained to India and the requested state. An exact district
    or locality match is required, and multiple distinct matching points are
    rejected rather than choosing an arbitrary coordinate.
    """
    normalized_state = _normalize_name(state)
    normalized_place = _normalize_name(district)
    if not normalized_state or not normalized_place:
        raise LocationResolutionError("Enter both a place name and its state.")

    client = session or requests.Session()
    try:
        response = client.get(
            GEOCODING_URL,
            params={
                "name": f"{district.strip()}, {state.strip()}, India",
                "count": 10,
                "language": "en",
                "format": "json",
            },
            timeout=(3.05, 10.0),
        )
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError) as exc:
        raise LocationProviderError("The place lookup service is unavailable.") from exc

    if not isinstance(payload, dict) or not isinstance(payload.get("results", []), list):
        raise LocationProviderError("The place lookup service returned an invalid response.")

    matches = []
    for result in payload.get("results", []):
        if not isinstance(result, dict) or str(result.get("country_code", "")).upper() != "IN":
            continue
        if not _same_state(normalized_state, str(result.get("admin1", ""))):
            continue
        names = {result.get("name"), result.get("admin2")}
        if not any(isinstance(name, str) and _normalize_name(name) == normalized_place for name in names):
            continue
        latitude, longitude = result.get("latitude"), result.get("longitude")
        if not isinstance(latitude, (int, float)) or not isinstance(longitude, (int, float)):
            continue
        if not math.isfinite(latitude) or not math.isfinite(longitude):
            continue
        if not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
            continue
        matches.append(result)

    unique_points = {
        (round(float(item["latitude"]), 6), round(float(item["longitude"]), 6)): item
        for item in matches
    }
    if not unique_points:
        raise LocationResolutionError(
            f"Could not find {district.strip()}, {state.strip()} in India. Check the place and state names."
        )
    if len(unique_points) > 1:
        raise LocationResolutionError(
            f"More than one location matches {district.strip()}, {state.strip()}. Weather lookup was not run."
        )

    result = next(iter(unique_points.values()))
    return {
        "name": str(result.get("name") or district.strip()),
        "state": str(result.get("admin1") or state.strip()),
        "country": "India",
        "latitude": float(result["latitude"]),
        "longitude": float(result["longitude"]),
    }
