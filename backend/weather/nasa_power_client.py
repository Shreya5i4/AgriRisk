from __future__ import annotations

import logging
import math
from datetime import date, datetime
from typing import Any, Iterable

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logger = logging.getLogger(__name__)

NASA_POWER_DAILY_POINT_URL = "https://power.larc.nasa.gov/api/temporal/daily/point"
NASA_POWER_COMMUNITY = "AG"
NASA_POWER_FILL_VALUE = -999.0
SUPPORTED_PARAMETERS = frozenset(
    {
        "PRECTOTCORR",
        "T2M",
        "T2M_MAX",
        "T2M_MIN",
        "RH2M",
        "WS2M",
        "ALLSKY_SFC_SW_DWN",
        "GWETROOT",
    }
)


class NASA_POWER_Error(RuntimeError):
    """A safe, user-facing failure while requesting NASA POWER data."""


def _as_date(value: date | str, field_name: str) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} must be an ISO date (YYYY-MM-DD)") from exc


class NASAPowerClient:
    """Small reusable client for the NASA POWER Daily Point API."""

    def __init__(
        self,
        *,
        timeout: tuple[float, float] = (5.0, 30.0),
        session: requests.Session | None = None,
    ) -> None:
        self.timeout = timeout
        self.session = session or requests.Session()
        if session is None:
            retry_policy = Retry(
                total=3,
                connect=3,
                read=3,
                status=3,
                backoff_factor=0.5,
                status_forcelist=(429, 500, 502, 503, 504),
                allowed_methods=frozenset({"GET"}),
                respect_retry_after_header=True,
            )
            adapter = HTTPAdapter(max_retries=retry_policy)
            self.session.mount("https://", adapter)
            self.session.mount("http://", adapter)

    def fetch_daily(
        self,
        *,
        latitude: float,
        longitude: float,
        start_date: date | str,
        end_date: date | str,
        parameters: Iterable[str],
    ) -> dict[str, Any]:
        """Fetch only the requested supported parameters and preserve daily values."""
        latitude = float(latitude)
        longitude = float(longitude)
        if not math.isfinite(latitude) or not -90 <= latitude <= 90:
            raise ValueError("latitude must be finite and between -90 and 90")
        if not math.isfinite(longitude) or not -180 <= longitude <= 180:
            raise ValueError("longitude must be finite and between -180 and 180")

        start = _as_date(start_date, "start_date")
        end = _as_date(end_date, "end_date")
        if start > end:
            raise ValueError("start_date must be on or before end_date")

        requested = tuple(dict.fromkeys(parameter.strip().upper() for parameter in parameters))
        if not requested:
            raise ValueError("At least one NASA POWER parameter must be requested")
        unsupported = sorted(set(requested) - SUPPORTED_PARAMETERS)
        if unsupported:
            raise ValueError(f"Unsupported NASA POWER parameters: {', '.join(unsupported)}")

        query = {
            "parameters": ",".join(requested),
            "community": NASA_POWER_COMMUNITY,
            "longitude": longitude,
            "latitude": latitude,
            "start": start.strftime("%Y%m%d"),
            "end": end.strftime("%Y%m%d"),
            "format": "JSON",
            "time-standard": "UTC",
        }
        logger.info(
            "Requesting NASA POWER daily data for %s,%s from %s to %s (%d parameters)",
            latitude,
            longitude,
            start,
            end,
            len(requested),
        )

        try:
            response = self.session.get(
                NASA_POWER_DAILY_POINT_URL,
                params=query,
                timeout=self.timeout,
            )
            response.raise_for_status()
        except requests.Timeout as exc:
            logger.warning("NASA POWER request timed out after retries")
            raise NASA_POWER_Error("NASA POWER request timed out; please retry later.") from exc
        except requests.HTTPError as exc:
            status = exc.response.status_code if exc.response is not None else "unknown"
            logger.warning("NASA POWER returned HTTP %s", status)
            raise NASA_POWER_Error(f"NASA POWER returned HTTP {status}.") from exc
        except requests.RequestException as exc:
            logger.warning("NASA POWER request failed: %s", exc.__class__.__name__)
            raise NASA_POWER_Error("Could not connect to NASA POWER.") from exc

        try:
            payload = response.json()
        except ValueError as exc:
            raise NASA_POWER_Error("NASA POWER returned invalid JSON.") from exc
        return self._validate_and_normalize(
            payload,
            latitude=latitude,
            longitude=longitude,
            start=start,
            end=end,
            requested=requested,
        )

    @staticmethod
    def _validate_and_normalize(
        payload: Any,
        *,
        latitude: float,
        longitude: float,
        start: date,
        end: date,
        requested: tuple[str, ...],
    ) -> dict[str, Any]:
        if not isinstance(payload, dict):
            raise NASA_POWER_Error("NASA POWER response must be a JSON object.")
        properties = payload.get("properties")
        parameter_data = properties.get("parameter") if isinstance(properties, dict) else None
        if not isinstance(parameter_data, dict):
            messages = payload.get("messages")
            reason = "; ".join(map(str, messages)) if isinstance(messages, list) else "missing properties.parameter"
            raise NASA_POWER_Error(f"NASA POWER response has no daily parameter data: {reason}")

        missing_parameters = [parameter for parameter in requested if parameter not in parameter_data]
        if missing_parameters:
            raise NASA_POWER_Error(
                "NASA POWER response omitted requested parameters: " + ", ".join(missing_parameters)
            )

        daily_values: dict[str, dict[str, float | int | None]] = {}
        for parameter in requested:
            series = parameter_data[parameter]
            if not isinstance(series, dict):
                raise NASA_POWER_Error(f"NASA POWER data for {parameter} is not a date-value object.")
            for date_key, value in series.items():
                try:
                    observed_date = datetime.strptime(str(date_key), "%Y%m%d").date()
                except ValueError as exc:
                    raise NASA_POWER_Error(f"NASA POWER returned an invalid date key for {parameter}.") from exc
                if observed_date < start or observed_date > end:
                    continue
                if value is None:
                    numeric_value = None
                else:
                    try:
                        numeric_value = float(value)
                    except (TypeError, ValueError) as exc:
                        raise NASA_POWER_Error(f"NASA POWER returned a non-numeric value for {parameter}.") from exc
                    if not math.isfinite(numeric_value):
                        raise NASA_POWER_Error(f"NASA POWER returned a non-finite value for {parameter}.")
                    if numeric_value.is_integer():
                        numeric_value = int(numeric_value)
                daily_values.setdefault(observed_date.isoformat(), {})[parameter] = numeric_value

        if not daily_values:
            raise NASA_POWER_Error("NASA POWER returned no daily records for the requested period.")

        daily_data = []
        for observed_date in sorted(daily_values):
            values = daily_values[observed_date]
            daily_data.append(
                {
                    "date": observed_date,
                    **{parameter: values.get(parameter) for parameter in requested},
                }
            )

        header = payload.get("header")
        return {
            "location": {"latitude": latitude, "longitude": longitude},
            "period": {"start": start.isoformat(), "end": end.isoformat()},
            "parameters": list(requested),
            "daily_data": daily_data,
            "missing_value_sentinel": NASA_POWER_FILL_VALUE,
            "api_metadata": header if isinstance(header, dict) else {},
            "source": {"provider": "NASA POWER", "api": "NASA POWER Daily API"},
        }