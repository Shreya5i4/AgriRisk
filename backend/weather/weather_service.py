from __future__ import annotations

import math
from datetime import date
from statistics import fmean
from typing import Any, Iterable

from weather.nasa_power_client import (
    NASA_POWER_FILL_VALUE,
    NASAPowerClient,
)

SUMMARY_PARAMETERS = {
    "avg_temperature": "T2M",
    "min_temperature": "T2M_MIN",
    "max_temperature": "T2M_MAX",
    "total_precipitation": "PRECTOTCORR",
    "avg_humidity": "RH2M",
    "avg_wind_speed": "WS2M",
    "avg_solar_radiation": "ALLSKY_SFC_SW_DWN",
    "avg_root_zone_soil_wetness": "GWETROOT",
}


def _valid_values(daily_data: list[dict[str, Any]], parameter: str) -> list[float]:
    values = []
    for record in daily_data:
        value = record.get(parameter)
        if value is None:
            continue
        numeric_value = float(value)
        if math.isfinite(numeric_value) and numeric_value != NASA_POWER_FILL_VALUE:
            values.append(numeric_value)
    return values


def summarize_daily_data(
    response: dict[str, Any], *, parameters: Iterable[str]
) -> dict[str, Any]:
    daily_data = response["daily_data"]
    selected_parameters = set(parameters)
    expected_days = (
        date.fromisoformat(response["period"]["end"])
        - date.fromisoformat(response["period"]["start"])
    ).days + 1

    summary: dict[str, float | None] = {}
    coverage: dict[str, dict[str, int]] = {}
    for summary_name, parameter in SUMMARY_PARAMETERS.items():
        if parameter not in selected_parameters:
            summary[summary_name] = None
            coverage[parameter] = {"valid_days": 0, "expected_days": expected_days}
            continue

        values = _valid_values(daily_data, parameter)
        coverage[parameter] = {
            "valid_days": len(values),
            "expected_days": expected_days,
        }
        if not values:
            summary[summary_name] = None
        elif summary_name == "min_temperature":
            summary[summary_name] = min(values)
        elif summary_name == "max_temperature":
            summary[summary_name] = max(values)
        elif summary_name == "total_precipitation":
            # Do not call a partial sum the period total when one or more days are missing.
            summary[summary_name] = sum(values) if len(values) == expected_days else None
        else:
            summary[summary_name] = fmean(values)

    return {"summary": summary, "coverage": coverage}


class WeatherService:
    """Fetch NASA POWER daily values and provide missing-aware period summaries."""

    def __init__(self, client: NASAPowerClient | None = None) -> None:
        self.client = client or NASAPowerClient()

    def get_weather(
        self,
        *,
        latitude: float,
        longitude: float,
        start_date: date | str,
        end_date: date | str,
        parameters: Iterable[str],
    ) -> dict[str, Any]:
        selected_parameters = tuple(parameters)
        response = self.client.fetch_daily(
            latitude=latitude,
            longitude=longitude,
            start_date=start_date,
            end_date=end_date,
            parameters=selected_parameters,
        )
        response.update(summarize_daily_data(response, parameters=selected_parameters))
        return response