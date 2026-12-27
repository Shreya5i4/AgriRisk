import unittest
from datetime import date
from unittest.mock import Mock

from weather.claim_weather import get_claim_weather_context


class ClaimWeatherContextTests(unittest.TestCase):
    def test_claim_location_and_incident_window_are_used(self) -> None:
        resolver = Mock(return_value={
            "name": "Hyderabad", "state": "Telangana", "country": "India",
            "latitude": 17.3, "longitude": 78.4,
        })
        service = Mock()
        service.get_weather.return_value = {
            "location": {"latitude": 17.3, "longitude": 78.4},
            "period": {"start": "2025-06-04", "end": "2025-06-18"},
            "summary": {"avg_temperature": 30.1},
            "coverage": {"T2M": {"valid_days": 15, "expected_days": 15}},
            "source": {"provider": "NASA POWER"},
        }

        context = get_claim_weather_context(
            {"state": "Telangana", "district": "Hyderabad", "event_date": "2025-06-11"},
            location_resolver=resolver,
            weather_service_factory=Mock(return_value=service),
        )

        resolver.assert_called_once_with("Telangana", "Hyderabad")
        self.assertEqual(service.get_weather.call_args.kwargs["start_date"], date(2025, 6, 4))
        self.assertEqual(service.get_weather.call_args.kwargs["end_date"], date(2025, 6, 18))
        self.assertEqual(context["status"], "available")
        self.assertEqual(context["summary"]["avg_temperature"], 30.1)

    def test_missing_location_or_weather_failure_is_non_blocking(self) -> None:
        missing = get_claim_weather_context({"state": "Telangana", "district": "Hyderabad"})
        self.assertEqual(missing["status"], "unavailable")

        failed = get_claim_weather_context(
            {"state": "Telangana", "district": "Hyderabad", "event_date": "2025-06-11"},
            location_resolver=Mock(side_effect=RuntimeError("geocoder down")),
        )
        self.assertEqual(failed["status"], "unavailable")
        self.assertIn("could not be resolved", failed["message"])


if __name__ == "__main__":
    unittest.main()
