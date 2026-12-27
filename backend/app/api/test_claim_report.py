import unittest
from unittest.mock import Mock, patch

from app.api.routes import claim_routes


class ClaimReportWeatherTests(unittest.TestCase):
    def test_report_receives_weather_context_and_does_not_decide_claim(self) -> None:
        claim = {
            "id": 9,
            "status": "submitted",
            "report": None,
            "assessment_inputs": {
                "state": "Telangana", "district": "Hyderabad", "event_date": "2025-06-11",
                "loss_type": "localized_calamity",
            },
            "assessment_result": {"status": "illustrative"},
            "agricultural_context": None,
            "weather_context": None,
        }
        store = Mock()
        store.get.return_value = claim

        def save_weather_context(claim_id, weather_context):
            claim["weather_context"] = weather_context
            return claim

        store.save_weather_context.side_effect = save_weather_context
        store.save_report.side_effect = lambda claim_id, report: {**claim, "report": report}
        engine = Mock()
        engine.recommend.return_value = {"answer": "Review aid", "sources": []}
        weather = {"status": "available", "place": "Hyderabad, Telangana, India", "summary": {"avg_temperature": 30.1}}

        with (
            patch.object(claim_routes, "get_claims_store", return_value=store),
            patch.object(claim_routes, "get_claim_weather_context", return_value=weather),
            patch.object(claim_routes, "get_risk_engine", return_value=engine),
        ):
            result = claim_routes.generate_report(9)

        context = engine.recommend.call_args.kwargs["context"]
        self.assertEqual(context["weather_context"], weather)
        self.assertEqual(result["status"], "submitted")
        self.assertEqual(result["report"]["answer"], "Review aid")
        store.save_weather_context.assert_called_once_with(9, weather)

    def test_gemini_failure_leaves_claim_pending(self) -> None:
        claim = {
            "id": 9,
            "status": "submitted",
            "report": None,
            "assessment_inputs": {"state": "Telangana", "district": "Hyderabad", "event_date": "2025-06-11"},
            "assessment_result": {},
            "agricultural_context": None,
            "weather_context": None,
        }
        store = Mock()
        store.get.return_value = claim
        store.save_weather_context.side_effect = lambda claim_id, weather: claim.update(weather_context=weather) or claim
        engine = Mock()
        engine.recommend.side_effect = RuntimeError("Groq unavailable")

        with (
            patch.object(claim_routes, "get_claims_store", return_value=store),
            patch.object(claim_routes, "get_claim_weather_context", return_value={"status": "unavailable"}),
            patch.object(claim_routes, "get_risk_engine", return_value=engine),
            self.assertRaises(RuntimeError),
        ):
            claim_routes.generate_report(9)

        self.assertEqual(claim["status"], "submitted")
        store.save_report.assert_not_called()


if __name__ == "__main__":
    unittest.main()
