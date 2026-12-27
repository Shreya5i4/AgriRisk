import unittest
from pathlib import Path
import tempfile
from unittest.mock import patch

import pandas as pd
from fastapi.testclient import TestClient

from app.main import app
from app.core.config import get_settings
from app.llm.llm_service import GroqLLMService
from app.ml.preprocessing import load_apy_data
from app.services.assessment_engine import AssessmentEngine
from app.services.apy_context_service import _load_cached_apy_data


COMPATIBLE_REQUEST = {
    "state": "Andaman and Nicobar Island",
    "district": "NICOBARS",
    "crop": "Arecanut",
    "crop_year": 2007,
    "season": "Kharif",
    "area": 2439.6,
}


class RiskContextRouteTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.settings = get_settings()
        self.previous_auth_database = self.settings.auth_database_path
        self.settings.auth_database_path = Path(self.temporary_directory.name) / "accounts.sqlite3"
        self.client = TestClient(app)
        registration = self.client.post("/api/auth/register", json={
            "full_name": "Test User",
            "email": "risk-context@example.test",
            "password": "secure-test-password-12",
        })
        self.assertEqual(registration.status_code, 201, registration.text)

    def tearDown(self) -> None:
        self.client.close()
        self.settings.auth_database_path = self.previous_auth_database
        self.temporary_directory.cleanup()

    def test_valid_apy_match_uses_real_historical_records(self) -> None:
        response = self.client.post("/api/risk-context", json=COMPATIBLE_REQUEST)

        self.assertEqual(response.status_code, 200)
        apy = response.json()["apy_context"]
        frame = load_apy_data()
        expected = frame[
            frame["State"].eq(COMPATIBLE_REQUEST["state"])
            & frame["District"].eq(COMPATIBLE_REQUEST["district"])
            & frame["Crop"].eq(COMPATIBLE_REQUEST["crop"])
            & frame["Season"].eq(COMPATIBLE_REQUEST["season"])
            & pd.to_numeric(frame["Crop_Year"], errors="coerce").le(COMPATIBLE_REQUEST["crop_year"])
        ].sort_values("Crop_Year", kind="stable")

        self.assertTrue(apy["matched"])
        self.assertEqual(apy["record_count"], len(expected))
        self.assertEqual(apy["available_years"], sorted(expected["Crop_Year"].unique().tolist()))
        self.assertEqual(apy["historical_records"][-1]["production"], float(expected.iloc[-1]["Production"]))
        self.assertEqual(apy["average_production"], float(expected["Production"].mean()))

    def test_no_apy_match_returns_empty_nullable_history(self) -> None:
        response = self.client.post(
            "/api/risk-context",
            json={**COMPATIBLE_REQUEST, "state": "State That Is Not In APY", "district": "No District"},
        )

        self.assertEqual(response.status_code, 200)
        apy = response.json()["apy_context"]
        self.assertFalse(apy["matched"])
        self.assertEqual(apy["record_count"], 0)
        self.assertEqual(apy["available_years"], [])
        self.assertEqual(apy["historical_records"], [])
        self.assertIsNone(apy["average_production"])
        self.assertIsNone(apy["latest_yield"])
        self.assertIn("No historical APY records", apy["message"])

    def test_compatible_real_input_returns_numeric_model_prediction(self) -> None:
        response = self.client.post("/api/risk-context", json=COMPATIBLE_REQUEST)

        self.assertEqual(response.status_code, 200)
        ml = response.json()["ml_context"]
        self.assertTrue(ml["prediction_available"])
        self.assertIsInstance(ml["predicted_production"], (int, float))
        self.assertEqual(ml["model_name"], "RandomForestRegressor")
        self.assertEqual(
            list(ml["feature_inputs"]),
            ["State", "District", "Crop", "Crop_Year", "Season", "Area"],
        )

    def test_unseen_model_category_keeps_matching_apy_history(self) -> None:
        request = {
            "state": "Assam",
            "district": "SOUTH SALMARA MANCACHAR",
            "crop": "Arecanut",
            "crop_year": 2019,
            "season": "Rabi",
            "area": 227.0,
        }
        response = self.client.post("/api/risk-context", json=request)

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["apy_context"]["matched"])
        ml = response.json()["ml_context"]
        self.assertFalse(ml["prediction_available"])
        self.assertIsNone(ml["predicted_production"])
        self.assertIn("District", ml["reason"])

    def test_apy_load_failure_does_not_block_model_prediction(self) -> None:
        _load_cached_apy_data.cache_clear()
        with patch(
            "app.services.apy_context_service._load_cached_apy_data",
            side_effect=OSError("dataset unavailable"),
        ):
            response = self.client.post("/api/risk-context", json=COMPATIBLE_REQUEST)

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertFalse(body["apy_context"]["available"])
        self.assertEqual(body["apy_context"]["message"], "Historical APY data is temporarily unavailable.")
        self.assertTrue(body["ml_context"]["prediction_available"])

    def test_endpoint_does_not_call_assessment_engine_or_gemini_and_returns_no_money(self) -> None:
        with (
            patch.object(AssessmentEngine, "assess") as assessment_call,
            patch.object(GroqLLMService, "generate_recommendation") as groq_call,
        ):
            response = self.client.post("/api/risk-context", json=COMPATIBLE_REQUEST)

        self.assertEqual(response.status_code, 200)
        body = response.json()
        assessment_call.assert_not_called()
        groq_call.assert_not_called()
        self.assertNotIn("estimated_amount_inr", body)
        self.assertNotIn("claim_amount", body)
        self.assertEqual(len(body["data_disclaimer"]), 5)


if __name__ == "__main__":
    unittest.main()
