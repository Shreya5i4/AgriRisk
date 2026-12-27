import unittest
from pathlib import Path
import tempfile
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app


class WeatherRouteTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.settings = get_settings()
        self.previous_auth_database = self.settings.auth_database_path
        self.settings.auth_database_path = Path(self.temporary_directory.name) / "accounts.sqlite3"
        self.client = TestClient(app)
        response = self.client.post("/api/auth/register", json={
            "full_name": "Weather User",
            "email": "weather@example.test",
            "password": "this-is-a-long-test-password",
        })
        self.assertEqual(response.status_code, 201, response.text)

    def tearDown(self) -> None:
        self.client.close()
        self.settings.auth_database_path = self.previous_auth_database
        self.temporary_directory.cleanup()

    @patch("app.api.routes.weather_routes.resolve_location")
    @patch("app.api.routes.weather_routes.WeatherService.get_weather")
    def test_weather_summary_resolves_place_and_uses_requested_period(self, get_weather, resolve) -> None:
        resolve.return_value = {
            "name": "Hyderabad", "state": "Telangana", "country": "India",
            "latitude": 17.385, "longitude": 78.487,
        }
        get_weather.return_value = {
            "location": {"latitude": 17.385, "longitude": 78.487},
            "period": {"start": "2025-06-01", "end": "2025-06-02"},
            "parameters": ["T2M"],
            "daily_data": [{"date": "2025-06-01", "T2M": 28.0}],
            "summary": {"avg_temperature": 28.0},
            "coverage": {"T2M": {"valid_days": 1, "expected_days": 2}},
            "source": {"provider": "NASA POWER", "api": "NASA POWER Daily API"},
        }
        response = self.client.post("/api/weather/daily", json={
            "place_name": "Hyderabad",
            "state": "Telangana",
            "start_date": "2025-06-01",
            "end_date": "2025-06-02",
        })
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["summary"]["avg_temperature"], 28.0)
        self.assertEqual(get_weather.call_args.kwargs["latitude"], 17.385)
        self.assertEqual(response.json()["location"]["name"], "Hyderabad")
        resolve.assert_called_once_with("Telangana", "Hyderabad")

    @patch("app.api.routes.weather_routes.resolve_location")
    def test_unresolved_place_returns_clear_client_error(self, resolve) -> None:
        from weather.location_service import LocationResolutionError

        resolve.side_effect = LocationResolutionError("Place was not found in the selected state.")
        response = self.client.post("/api/weather/daily", json={
            "place_name": "Unknown Place",
            "state": "Telangana",
            "start_date": "2025-06-01",
            "end_date": "2025-06-02",
        })
        self.assertEqual(response.status_code, 422)
        self.assertIn("Place was not found", response.json()["detail"])

    def test_weather_request_limits_range(self) -> None:
        response = self.client.post("/api/weather/daily", json={
            "place_name": "Hyderabad",
            "state": "Telangana",
            "start_date": "2025-01-01",
            "end_date": "2025-05-01",
        })
        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
