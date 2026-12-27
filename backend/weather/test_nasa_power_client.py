"""Tests for NASA POWER integration.

The live connection check uses (0, 0), the documented point in NASA POWER's own
Daily API example. It is solely a service-connectivity test, not a farmer location.
Run mocked tests with `python -m unittest weather.test_nasa_power_client` from backend/.
Add `--live` to this file's direct invocation to make the network request.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import Mock

from weather.location_service import LocationResolutionError, resolve_location
from weather.nasa_power_client import (
    NASA_POWER_DAILY_POINT_URL,
    NASA_POWER_FILL_VALUE,
    NASA_POWER_Error,
    NASAPowerClient,
)
from weather.weather_service import WeatherService


SAMPLE_TEST_COORDINATE = {"latitude": 0.0, "longitude": 0.0}
SAMPLE_TEST_DATES = ("2024-01-01", "2024-01-02", "2024-01-03")


def _sample_payload() -> dict:
    return {
        "header": {"api": "Daily"},
        "properties": {
            "parameter": {
                "T2M": {"20240101": 10.0, "20240102": 12.0, "20240103": 14.0},
                "T2M_MIN": {"20240101": 4.0, "20240102": 6.0, "20240103": 8.0},
                "T2M_MAX": {"20240101": 16.0, "20240102": 18.0, "20240103": 20.0},
                "PRECTOTCORR": {"20240101": 1.0, "20240102": 2.0, "20240103": 3.0},
                "RH2M": {"20240101": 40.0, "20240102": 50.0, "20240103": 60.0},
                "WS2M": {"20240101": 1.0, "20240102": 2.0, "20240103": 3.0},
                "ALLSKY_SFC_SW_DWN": {"20240101": 5.0, "20240102": 6.0, "20240103": 7.0},
                "GWETROOT": {"20240101": 0.2, "20240102": 0.3, "20240103": 0.4},
            }
        },
    }


class NASAPowerClientTests(unittest.TestCase):
    def test_client_requests_only_selected_parameters_and_normalizes_daily_dates(self) -> None:
        session = Mock()
        response = Mock()
        response.json.return_value = _sample_payload()
        session.get.return_value = response
        client = NASAPowerClient(session=session)

        result = client.fetch_daily(
            **SAMPLE_TEST_COORDINATE,
            start_date=SAMPLE_TEST_DATES[0],
            end_date=SAMPLE_TEST_DATES[2],
            parameters=["T2M", "PRECTOTCORR"],
        )

        self.assertEqual(result["parameters"], ["T2M", "PRECTOTCORR"])
        self.assertEqual(len(result["daily_data"]), 3)
        self.assertEqual(result["daily_data"][0]["date"], "2024-01-01")
        self.assertEqual(result["daily_data"][0]["T2M"], 10)
        self.assertNotIn("RH2M", result["daily_data"][0])
        request_url = session.get.call_args.args[0]
        request_kwargs = session.get.call_args.kwargs
        self.assertEqual(request_url, NASA_POWER_DAILY_POINT_URL)
        self.assertEqual(request_kwargs["params"]["parameters"], "T2M,PRECTOTCORR")
        response.raise_for_status.assert_called_once()

    def test_weather_summary_excludes_nasa_fill_values_and_marks_partial_precipitation(self) -> None:
        payload = _sample_payload()
        payload["properties"]["parameter"]["T2M"]["20240102"] = NASA_POWER_FILL_VALUE
        payload["properties"]["parameter"]["PRECTOTCORR"]["20240102"] = NASA_POWER_FILL_VALUE
        session = Mock()
        response = Mock()
        response.json.return_value = payload
        session.get.return_value = response
        service = WeatherService(client=NASAPowerClient(session=session))

        result = service.get_weather(
            **SAMPLE_TEST_COORDINATE,
            start_date=SAMPLE_TEST_DATES[0],
            end_date=SAMPLE_TEST_DATES[2],
            parameters=["T2M", "PRECTOTCORR"],
        )

        self.assertEqual(result["daily_data"][1]["T2M"], NASA_POWER_FILL_VALUE)
        self.assertEqual(result["summary"]["avg_temperature"], 12.0)
        self.assertIsNone(result["summary"]["total_precipitation"])
        self.assertEqual(result["coverage"]["T2M"]["valid_days"], 2)

    def test_rejects_unsupported_parameters(self) -> None:
        client = NASAPowerClient(session=Mock())
        with self.assertRaises(ValueError):
            client.fetch_daily(
                **SAMPLE_TEST_COORDINATE,
                start_date=SAMPLE_TEST_DATES[0],
                end_date=SAMPLE_TEST_DATES[2],
                parameters=["MADE_UP_WEATHER_FIELD"],
            )

    def test_location_resolver_accepts_exact_place_match_in_requested_state(self) -> None:
        session = Mock()
        response = Mock()
        response.json.return_value = {"results": [{
            "name": "Example District", "admin1": "Example State", "country_code": "IN",
            "latitude": 17.3, "longitude": 78.4,
        }]}
        session.get.return_value = response

        result = resolve_location("Example State", "Example District", session=session)

        self.assertEqual(result["name"], "Example District")
        self.assertEqual(result["latitude"], 17.3)
        self.assertEqual(session.get.call_args.kwargs["params"]["name"], "Example District, Example State, India")

    def test_location_resolver_rejects_ambiguous_places(self) -> None:
        session = Mock()
        response = Mock()
        response.json.return_value = {"results": [
            {"name": "Example District", "admin1": "Example State", "country_code": "IN", "latitude": 17.3, "longitude": 78.4},
            {"name": "Example District", "admin1": "Example State", "country_code": "IN", "latitude": 17.4, "longitude": 78.5},
        ]}
        session.get.return_value = response

        with self.assertRaisesRegex(LocationResolutionError, "More than one location"):
            resolve_location("Example State", "Example District", session=session)

    def test_location_resolver_rejects_results_from_another_state_or_country(self) -> None:
        session = Mock()
        response = Mock()
        response.json.return_value = {"results": [
            {"name": "Example District", "admin1": "Other State", "country_code": "IN", "latitude": 17.3, "longitude": 78.4},
            {"name": "Example District", "admin1": "Example State", "country_code": "US", "latitude": 17.3, "longitude": 78.4},
        ]}
        session.get.return_value = response

        with self.assertRaises(LocationResolutionError):
            resolve_location("Example State", "Example District", session=session)


def run_live_connection_test() -> None:
    # NASA's Daily API documentation uses the point (0, 0) in its example request.
    # This sample is used only to verify API connectivity; it is not a farmer location.
    client = NASAPowerClient()
    result = client.fetch_daily(
        **SAMPLE_TEST_COORDINATE,
        start_date=SAMPLE_TEST_DATES[0],
        end_date=SAMPLE_TEST_DATES[2],
        parameters=["T2M"],
    )
    print(f"NASA POWER live test succeeded: received {len(result['daily_data'])} daily records.")


if __name__ == "__main__":
    if "--live" in sys.argv:
        run_live_connection_test()
    else:
        unittest.main(argv=[str(Path(__file__))])
