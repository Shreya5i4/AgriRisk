import unittest
from pathlib import Path
import tempfile
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.llm.llm_service import GroqLLMService
from app.main import app
from app.core.config import get_settings


class AssessmentRouteTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.settings = get_settings()
        self.previous_auth_database = self.settings.auth_database_path
        self.settings.auth_database_path = Path(self.temporary_directory.name) / "accounts.sqlite3"
        self.client = TestClient(app)
        registration = self.client.post("/api/auth/register", json={
            "full_name": "Test User",
            "email": "assessment@example.test",
            "password": "secure-test-password-12",
        })
        self.assertEqual(registration.status_code, 201, registration.text)
        self.common = {
            "state": "Example State",
            "district": "Example District",
            "insurance_unit": "Example IU",
            "crop": "Example Crop",
            "crop_year": 2025,
            "season": "Kharif",
            "insured_area_hectares": 2,
            "notified_sum_insured_per_hectare": 1000,
            "policy_enrollment_confirmed": True,
            "premium_paid_before_peril": True,
        }

    def tearDown(self) -> None:
        self.client.close()
        self.settings.auth_database_path = self.previous_auth_database
        self.temporary_directory.cleanup()
    def test_valid_illustrative_yield_based_request(self) -> None:
        response = self.client.post(
            "/api/assessment",
            json={
                **self.common,
                "loss_type": "yield_based",
                "threshold_yield": 100,
                "actual_yield": 60,
                "user_assumptions": ["Illustrative user-supplied inputs."],
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "illustrative")
        self.assertEqual(response.json()["estimated_amount_inr"], 800)

    def test_missing_yield_inputs_return_insufficient_response(self) -> None:
        response = self.client.post(
            "/api/assessment",
            json={**self.common, "loss_type": "yield_based"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "insufficient_verified_inputs")
        self.assertIsNone(response.json()["estimated_amount_inr"])
        self.assertIn("threshold_yield", response.json()["missing_inputs"])
        self.assertIn("actual_yield", response.json()["missing_inputs"])

    def test_invalid_percentage_returns_422(self) -> None:
        response = self.client.post(
            "/api/assessment",
            json={
                **self.common,
                "loss_type": "localized_calamity",
                "affected_area_percentage": 0.25,
                "crop_loss_percentage": 1.01,
            },
        )

        self.assertEqual(response.status_code, 422)

    def test_valid_prevented_sowing_request(self) -> None:
        response = self.client.post(
            "/api/assessment",
            json={
                **self.common,
                "loss_type": "prevented_sowing",
                "notification_applicable": True,
                "eligibility_confirmed": True,
                "affected_area_eligible": True,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "illustrative")
        self.assertEqual(response.json()["estimated_amount_inr"], 500)

    def test_valid_localized_calamity_request(self) -> None:
        response = self.client.post(
            "/api/assessment",
            json={
                **self.common,
                "loss_type": "localized_calamity",
                "notification_applicable": True,
                "eligibility_confirmed": True,
                "affected_area_percentage": 0.25,
                "crop_loss_percentage": 0.4,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "illustrative")
        self.assertEqual(response.json()["estimated_amount_inr"], 200)

    def test_valid_post_harvest_loss_request(self) -> None:
        response = self.client.post(
            "/api/assessment",
            json={
                **self.common,
                "loss_type": "post_harvest_loss",
                "available_sum_insured": 800,
                "notification_applicable": True,
                "eligibility_confirmed": True,
                "harvest_timing_eligible": True,
                "crop_loss_percentage": 0.25,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "illustrative")
        self.assertEqual(response.json()["estimated_amount_inr"], 200)

    def test_assessment_endpoint_does_not_call_groq(self) -> None:
        with patch.object(GroqLLMService, "generate_recommendation") as groq_call:
            response = self.client.post(
                "/api/assessment",
                json={
                    **self.common,
                    "loss_type": "yield_based",
                    "threshold_yield": 100,
                    "actual_yield": 60,
                },
            )

        self.assertEqual(response.status_code, 200)
        groq_call.assert_not_called()

    def test_openapi_documents_assessment_request_and_response(self) -> None:
        schema = self.client.get("/openapi.json").json()
        operation = schema["paths"]["/api/assessment"]["post"]

        self.assertIn("requestBody", operation)
        self.assertIn("200", operation["responses"])
        self.assertEqual(
            operation["responses"]["200"]["content"]["application/json"]["schema"]["$ref"],
            "#/components/schemas/AssessmentResponse",
        )


if __name__ == "__main__":
    unittest.main()
