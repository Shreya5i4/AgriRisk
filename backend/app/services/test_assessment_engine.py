import unittest

from pydantic import ValidationError

from app.schemas.assessment import AssessmentInput
from app.services.assessment_engine import AssessmentEngine


def _verified_input(loss_type: str, **overrides: object) -> AssessmentInput:
    values: dict[str, object] = {
        "state": "Example State",
        "district": "Example District",
        "insurance_unit": "Example IU",
        "crop": "Example Crop",
        "crop_year": 2025,
        "season": "Kharif",
        "loss_type": loss_type,
        "insured_area_hectares": 2.0,
        "notified_sum_insured_per_hectare": 1000.0,
        "policy_verified": True,
        "policy_enrollment_confirmed": True,
        "policy_enrollment_verified": True,
        "premium_paid_before_peril": True,
        "premium_status_verified": True,
        "insured_area_verified": True,
        "sum_insured_verified": True,
    }
    if loss_type == "yield_based":
        values.update(
            {
                "threshold_yield": 100.0,
                "actual_yield": 60.0,
                "official_yield_verified": True,
            }
        )
    elif loss_type == "prevented_sowing":
        values.update(
            {
                "notification_applicable": True,
                "notification_verified": True,
                "eligibility_confirmed": True,
                "affected_area_eligible": True,
            }
        )
    elif loss_type == "localized_calamity":
        values.update(
            {
                "notification_applicable": True,
                "notification_verified": True,
                "eligibility_confirmed": True,
                "affected_area_percentage": 0.4,
                "crop_loss_percentage": 0.5,
                "loss_assessment_verified": True,
            }
        )
    elif loss_type == "post_harvest_loss":
        values.update(
            {
                "available_sum_insured": 800.0,
                "available_sum_insured_verified": True,
                "notification_applicable": True,
                "notification_verified": True,
                "eligibility_confirmed": True,
                "harvest_timing_eligible": True,
                "crop_loss_percentage": 0.25,
                "loss_assessment_verified": True,
            }
        )
    values.update(overrides)
    return AssessmentInput.model_validate(values)


class AssessmentEngineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = AssessmentEngine()

    def test_yield_based_verified_calculation(self) -> None:
        result = self.engine.assess(_verified_input("yield_based"))

        self.assertEqual(result.status, "verified")
        self.assertEqual(result.estimated_amount_inr, 800.0)
        self.assertEqual(result.calculation["shortfall_ratio"], 0.4)
        self.assertEqual(result.policy_basis[2].page, 88)

    def test_yield_based_missing_actual_yield_is_insufficient(self) -> None:
        values = _verified_input("yield_based").model_dump()
        values["actual_yield"] = None

        result = self.engine.assess(AssessmentInput.model_validate(values))

        self.assertEqual(result.status, "insufficient_verified_inputs")
        self.assertIsNone(result.estimated_amount_inr)
        self.assertIn("actual_yield", result.missing_inputs)
        self.assertEqual(result.inputs_used["threshold_yield"], 100.0)
        self.assertEqual(result.inputs_used["notified_sum_insured_per_hectare"], 1000.0)

    def test_yield_based_claim_is_floored_at_zero(self) -> None:
        result = self.engine.assess(_verified_input("yield_based", actual_yield=120.0))

        self.assertEqual(result.estimated_amount_inr, 0.0)
        self.assertTrue(result.calculation["negative_claim_floor_applied"])
        self.assertEqual(result.calculation["amount_before_zero_floor"], -400.0)

    def test_yield_based_prior_claim_requires_explicit_available_balance(self) -> None:
        result = self.engine.assess(_verified_input("yield_based", prior_claim_amount=100.0))

        self.assertEqual(result.status, "insufficient_verified_inputs")
        self.assertIn("available_sum_insured", result.missing_inputs)
        self.assertIsNone(result.estimated_amount_inr)

    def test_prevented_sowing_verified_calculation(self) -> None:
        result = self.engine.assess(_verified_input("prevented_sowing"))

        self.assertEqual(result.status, "verified")
        self.assertEqual(result.estimated_amount_inr, 500.0)
        self.assertEqual(result.calculation["benefit_rate"], 0.25)

    def test_prevented_sowing_requires_eligibility_confirmation(self) -> None:
        result = self.engine.assess(
            _verified_input("prevented_sowing", affected_area_eligible=None)
        )

        self.assertEqual(result.status, "insufficient_verified_inputs")
        self.assertIn("affected_area_eligible", result.missing_inputs)
        self.assertIsNone(result.estimated_amount_inr)

    def test_ineligible_prevented_sowing_returns_no_amount(self) -> None:
        result = self.engine.assess(
            _verified_input("prevented_sowing", affected_area_eligible=False)
        )

        self.assertEqual(result.status, "insufficient_verified_inputs")
        self.assertIsNone(result.estimated_amount_inr)
        self.assertTrue(result.blocking_reasons)

    def test_localized_calamity_verified_calculation(self) -> None:
        result = self.engine.assess(_verified_input("localized_calamity"))

        self.assertEqual(result.status, "verified")
        self.assertEqual(result.estimated_amount_inr, 400.0)
        self.assertEqual(result.calculation["affected_area_percentage"], 0.4)

    def test_localized_calamity_missing_loss_assessment_value_is_insufficient(self) -> None:
        result = self.engine.assess(
            _verified_input("localized_calamity", crop_loss_percentage=None)
        )

        self.assertEqual(result.status, "insufficient_verified_inputs")
        self.assertIn("crop_loss_percentage", result.missing_inputs)
        self.assertIsNone(result.estimated_amount_inr)

    def test_post_harvest_verified_calculation_uses_available_sum_insured(self) -> None:
        result = self.engine.assess(_verified_input("post_harvest_loss"))

        self.assertEqual(result.status, "verified")
        self.assertEqual(result.estimated_amount_inr, 200.0)
        self.assertEqual(result.calculation["available_sum_insured"], 800.0)

    def test_post_harvest_requires_residual_sum_insured(self) -> None:
        result = self.engine.assess(
            _verified_input("post_harvest_loss", available_sum_insured=None)
        )

        self.assertEqual(result.status, "insufficient_verified_inputs")
        self.assertIn("available_sum_insured", result.missing_inputs)
        self.assertIsNone(result.estimated_amount_inr)

    def test_unverified_explicit_inputs_are_illustrative(self) -> None:
        result = self.engine.assess(
            _verified_input(
                "yield_based",
                policy_verified=False,
                official_yield_verified=False,
                sum_insured_verified=False,
                insured_area_verified=False,
            )
        )

        self.assertEqual(result.status, "illustrative")
        self.assertEqual(result.estimated_amount_inr, 800.0)
        self.assertIn(
            "This is an illustrative estimate, not an official PMFBY claim settlement.",
            result.assumptions,
        )

    def test_unverified_inputs_are_illustrative_for_every_assessment_type(self) -> None:
        for loss_type in (
            "yield_based",
            "prevented_sowing",
            "localized_calamity",
            "post_harvest_loss",
        ):
            with self.subTest(loss_type=loss_type):
                result = self.engine.assess(
                    _verified_input(
                        loss_type,
                        policy_verified=False,
                        policy_enrollment_verified=False,
                        premium_status_verified=False,
                        insured_area_verified=False,
                        sum_insured_verified=False,
                        available_sum_insured_verified=False,
                        official_yield_verified=False,
                        notification_verified=False,
                        loss_assessment_verified=False,
                    )
                )

                self.assertEqual(result.status, "illustrative")
                self.assertIsNotNone(result.estimated_amount_inr)
                self.assertTrue(result.assumptions)

    def test_missing_enrollment_or_premium_status_is_insufficient(self) -> None:
        result = self.engine.assess(
            _verified_input(
                "yield_based",
                policy_enrollment_confirmed=None,
                premium_paid_before_peril=None,
            )
        )

        self.assertEqual(result.status, "insufficient_verified_inputs")
        self.assertIn("policy_enrollment_confirmed", result.missing_inputs)
        self.assertIn("premium_paid_before_peril", result.missing_inputs)

    def test_invalid_percentages_are_rejected(self) -> None:
        for field, value in (
            ("indemnity_level", 1.01),
            ("affected_area_percentage", -0.01),
            ("crop_loss_percentage", 1.01),
        ):
            with self.subTest(field=field):
                with self.assertRaises(ValidationError):
                    _verified_input("localized_calamity", **{field: value})

    def test_negative_amounts_and_yields_are_rejected(self) -> None:
        for field, value in (
            ("notified_sum_insured_per_hectare", -1),
            ("available_sum_insured", -1),
            ("prior_claim_amount", -1),
            ("actual_yield", -1),
            ("insured_area_hectares", -1),
            ("actual_yield", float("nan")),
            ("available_sum_insured", float("inf")),
        ):
            with self.subTest(field=field):
                with self.assertRaises(ValidationError):
                    _verified_input("yield_based", **{field: value})

    def test_zero_threshold_yield_is_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            _verified_input("yield_based", threshold_yield=0)

    def test_available_sum_insured_cannot_exceed_total(self) -> None:
        result = self.engine.assess(
            _verified_input("post_harvest_loss", available_sum_insured=3000.0)
        )

        self.assertEqual(result.status, "insufficient_verified_inputs")
        self.assertIsNone(result.estimated_amount_inr)
        self.assertIn("available_sum_insured_exceeds_total_sum_insured", result.blocking_reasons)

    def test_sum_insured_overflow_returns_structured_blocker(self) -> None:
        result = self.engine.assess(
            _verified_input(
                "yield_based",
                insured_area_hectares=1e308,
                notified_sum_insured_per_hectare=1e308,
            )
        )

        self.assertEqual(result.status, "insufficient_verified_inputs")
        self.assertIsNone(result.estimated_amount_inr)
        self.assertIn("sum_insured_exceeds_supported_numeric_range", result.blocking_reasons)


if __name__ == "__main__":
    unittest.main()