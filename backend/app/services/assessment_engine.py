from decimal import Decimal
import math
from typing import Any

from app.schemas.assessment import (
    AssessmentInput,
    AssessmentResponse,
    AssessmentType,
    PolicyReference,
)


_GUIDELINES = "operational_guidelines_pmfby.pdf"

_POLICY_BASIS: dict[AssessmentType, list[PolicyReference]] = {
    "yield_based": [
        PolicyReference(
            source=_GUIDELINES,
            page=47,
            chunk_id="operational_guidelines_pmfby.pdf:p0047:c0001",
            rule="Individual SI is notified SI per hectare multiplied by insured area.",
        ),
        PolicyReference(
            source=_GUIDELINES,
            page=35,
            chunk_id="operational_guidelines_pmfby.pdf:p0035:c0002",
            rule="TY uses the best five yearly yields from the past seven years and the notified indemnity level.",
        ),
        PolicyReference(
            source=_GUIDELINES,
            page=88,
            chunk_id="operational_guidelines_pmfby.pdf:p0088:c0002",
            rule="Basic yield-based claim formula at Insurance Unit level.",
        ),
        PolicyReference(
            source=_GUIDELINES,
            page=120,
            chunk_id="operational_guidelines_pmfby.pdf:p0120:c0001",
            rule="For applicable subsequent events, final yield claim uses the available balance of SI.",
        ),
    ],
    "prevented_sowing": [
        PolicyReference(
            source=_GUIDELINES,
            page=47,
            chunk_id="operational_guidelines_pmfby.pdf:p0047:c0001",
            rule="Individual SI is notified SI per hectare multiplied by insured area.",
        ),
        PolicyReference(
            source=_GUIDELINES,
            page=89,
            chunk_id="operational_guidelines_pmfby.pdf:p0089:c0001",
            rule="Prevented-sowing trigger requires more than 75% of normal sown area affected, subject to notification and crop-calendar conditions.",
        ),
        PolicyReference(
            source=_GUIDELINES,
            page=89,
            chunk_id="operational_guidelines_pmfby.pdf:p0089:c0002",
            rule="Normal sown area is based on actual sown area of the preceding three seasons; premium must be debited before peril notification.",
        ),
        PolicyReference(
            source=_GUIDELINES,
            page=92,
            chunk_id="operational_guidelines_pmfby.pdf:p0092:c0001",
            rule="Documented prevented-sowing benefit is SI multiplied by 25%.",
        ),
    ],
    "localized_calamity": [
        PolicyReference(
            source=_GUIDELINES,
            page=47,
            chunk_id="operational_guidelines_pmfby.pdf:p0047:c0001",
            rule="Individual SI is notified SI per hectare multiplied by insured area.",
        ),
        PolicyReference(
            source=_GUIDELINES,
            page=102,
            chunk_id="operational_guidelines_pmfby.pdf:p0102:c0001",
            rule="Localized loss is covered for notified perils/crops and is subject to joint survey.",
        ),
        PolicyReference(
            source=_GUIDELINES,
            page=111,
            chunk_id="operational_guidelines_pmfby.pdf:p0111:c0000",
            rule="Localized-claim illustration defines payout as SI × affected-area percentage × assessed crop-loss percentage.",
        ),
        PolicyReference(
            source=_GUIDELINES,
            page=103,
            chunk_id="operational_guidelines_pmfby.pdf:p0103:c0000",
            rule="Weather and other proxy indicators support qualification for physical loss assessment; the guideline calls for a separate notified SOP.",
        ),
    ],
    "post_harvest_loss": [
        PolicyReference(
            source=_GUIDELINES,
            page=111,
            chunk_id="operational_guidelines_pmfby.pdf:p0111:c0001",
            rule="Post-harvest cover applies to specified perils and notified crop/harvest windows.",
        ),
        PolicyReference(
            source=_GUIDELINES,
            page=111,
            chunk_id="operational_guidelines_pmfby.pdf:p0111:c0002",
            rule="Cut-and-spread/small-bundled crop drying is covered up to 14 days from harvest, subject to notification and joint survey.",
        ),
        PolicyReference(
            source=_GUIDELINES,
            page=200,
            chunk_id="operational_guidelines_pmfby.pdf:p0200:c0002",
            rule="Worked claim table multiplies residual SI by the assessed post-harvest loss percentage.",
        ),
        PolicyReference(
            source=_GUIDELINES,
            page=116,
            chunk_id="operational_guidelines_pmfby.pdf:p0116:c0000",
            rule="Post-harvest loss intimation and assessment follow the specified crop-insurance channels and timelines.",
        ),
    ],
}


class AssessmentEngine:
    """Calculate policy-grounded amounts without inferring unprovided inputs."""

    def assess(self, inputs: AssessmentInput) -> AssessmentResponse:
        missing_inputs: list[str] = []
        blocking_reasons: list[str] = []
        assumptions: list[str] = []

        self._require_confirmation(
            inputs.policy_enrollment_confirmed,
            "policy_enrollment_confirmed",
            missing_inputs,
            blocking_reasons,
        )
        self._require_confirmation(
            inputs.premium_paid_before_peril,
            "premium_paid_before_peril",
            missing_inputs,
            blocking_reasons,
        )

        if inputs.loss_type == "post_harvest_loss":
            sum_insured, sum_insured_inputs, sum_insured_verified = self._resolve_sum_insured(
                inputs, require_available=True
            )
        else:
            sum_insured, sum_insured_inputs, sum_insured_verified = self._resolve_sum_insured(inputs)
        missing_inputs.extend(sum_insured_inputs.get("missing_inputs", []))
        blocking_reasons.extend(sum_insured_inputs.get("blocking_reasons", []))

        if inputs.loss_type == "yield_based":
            required_values = {
                "threshold_yield": inputs.threshold_yield,
                "actual_yield": inputs.actual_yield,
            }
            missing_inputs.extend(name for name, value in required_values.items() if value is None)
        elif inputs.loss_type == "prevented_sowing":
            self._require_confirmation(
                inputs.notification_applicable,
                "notification_applicable",
                missing_inputs,
                blocking_reasons,
            )
            self._require_confirmation(
                inputs.eligibility_confirmed,
                "eligibility_confirmed",
                missing_inputs,
                blocking_reasons,
            )
            self._require_confirmation(
                inputs.affected_area_eligible,
                "affected_area_eligible",
                missing_inputs,
                blocking_reasons,
            )
        elif inputs.loss_type == "localized_calamity":
            for name, value in (
                ("affected_area_percentage", inputs.affected_area_percentage),
                ("crop_loss_percentage", inputs.crop_loss_percentage),
            ):
                if value is None:
                    missing_inputs.append(name)
            self._require_confirmation(
                inputs.notification_applicable,
                "notification_applicable",
                missing_inputs,
                blocking_reasons,
            )
            self._require_confirmation(
                inputs.eligibility_confirmed,
                "eligibility_confirmed",
                missing_inputs,
                blocking_reasons,
            )
        else:
            if inputs.crop_loss_percentage is None:
                missing_inputs.append("crop_loss_percentage")
            self._require_confirmation(
                inputs.notification_applicable,
                "notification_applicable",
                missing_inputs,
                blocking_reasons,
            )
            self._require_confirmation(
                inputs.eligibility_confirmed,
                "eligibility_confirmed",
                missing_inputs,
                blocking_reasons,
            )
            self._require_confirmation(
                inputs.harvest_timing_eligible,
                "harvest_timing_eligible",
                missing_inputs,
                blocking_reasons,
            )

        if missing_inputs or blocking_reasons:
            return AssessmentResponse(
                status="insufficient_verified_inputs",
                assessment_type=inputs.loss_type,
                estimated_amount_inr=None,
                calculation={},
                inputs_used=self._provided_context(inputs),
                missing_inputs=sorted(set(missing_inputs)),
                blocking_reasons=blocking_reasons,
                assumptions=[],
                policy_basis=list(_POLICY_BASIS[inputs.loss_type]),
            )

        assert sum_insured is not None
        calculation, amount = self._calculate(inputs, sum_insured)
        assumptions.extend(self._verification_assumptions(inputs, sum_insured_verified))
        assumptions.extend(inputs.user_assumptions)
        status = "illustrative" if assumptions else "verified"
        if status == "illustrative":
            assumptions.append("This is an illustrative estimate, not an official PMFBY claim settlement.")

        inputs_used = self._provided_context(inputs)
        inputs_used.update(sum_insured_inputs.get("inputs_used", {}))
        if inputs.loss_type == "yield_based":
            inputs_used.update(
                {
                    "threshold_yield": inputs.threshold_yield,
                    "actual_yield": inputs.actual_yield,
                }
            )
        elif inputs.loss_type == "localized_calamity":
            inputs_used.update(
                {
                    "affected_area_percentage": inputs.affected_area_percentage,
                    "crop_loss_percentage": inputs.crop_loss_percentage,
                }
            )
        elif inputs.loss_type == "post_harvest_loss":
            inputs_used["crop_loss_percentage"] = inputs.crop_loss_percentage

        return AssessmentResponse(
            status=status,
            assessment_type=inputs.loss_type,
            estimated_amount_inr=float(amount),
            calculation=calculation,
            inputs_used=inputs_used,
            missing_inputs=[],
            blocking_reasons=[],
            assumptions=assumptions,
            policy_basis=list(_POLICY_BASIS[inputs.loss_type]),
        )

    @staticmethod
    def _require_confirmation(
        value: bool | None,
        name: str,
        missing_inputs: list[str],
        blocking_reasons: list[str],
    ) -> None:
        if value is None:
            missing_inputs.append(name)
        elif value is False:
            blocking_reasons.append(f"{name} is explicitly false; no payable estimate was calculated.")

    @staticmethod
    def _resolve_sum_insured(
        inputs: AssessmentInput, *, require_available: bool = False
    ) -> tuple[Decimal | None, dict[str, Any], bool]:
        total_sum_insured = None
        if inputs.notified_sum_insured_per_hectare is not None and inputs.insured_area_hectares is not None:
            total_sum_insured = Decimal(str(inputs.notified_sum_insured_per_hectare)) * Decimal(
                str(inputs.insured_area_hectares)
            )
            if inputs.prior_claim_amount is not None and Decimal(str(inputs.prior_claim_amount)) > total_sum_insured:
                return None, {
                    "missing_inputs": [],
                    "blocking_reasons": ["prior_claim_amount_exceeds_total_sum_insured"],
                }, False

        if inputs.available_sum_insured is not None:
            amount = Decimal(str(inputs.available_sum_insured))
            if total_sum_insured is not None and amount > total_sum_insured:
                return None, {
                    "missing_inputs": [],
                    "blocking_reasons": ["available_sum_insured_exceeds_total_sum_insured"],
                }, False
            if not AssessmentEngine._fits_numeric_response(amount):
                return None, {
                    "missing_inputs": [],
                    "blocking_reasons": ["sum_insured_exceeds_supported_numeric_range"],
                }, False
            return amount, {
                "missing_inputs": [],
                "inputs_used": {"available_sum_insured": float(amount)},
            }, inputs.available_sum_insured_verified

        if require_available or (inputs.prior_claim_amount is not None and inputs.prior_claim_amount > 0):
            return None, {"missing_inputs": ["available_sum_insured"], "inputs_used": {}}, False

        missing = []
        if inputs.notified_sum_insured_per_hectare is None:
            missing.append("notified_sum_insured_per_hectare")
        if inputs.insured_area_hectares is None:
            missing.append("insured_area_hectares")
        if missing:
            return None, {"missing_inputs": missing, "inputs_used": {}}, False

        amount = Decimal(str(inputs.notified_sum_insured_per_hectare)) * Decimal(
            str(inputs.insured_area_hectares)
        )
        if inputs.prior_claim_amount is not None and Decimal(str(inputs.prior_claim_amount)) > amount:
            return None, {
                "missing_inputs": [],
                "blocking_reasons": ["prior_claim_amount_exceeds_total_sum_insured"],
            }, False
        if not AssessmentEngine._fits_numeric_response(amount):
            return None, {
                "missing_inputs": [],
                "blocking_reasons": ["sum_insured_exceeds_supported_numeric_range"],
            }, False
        return amount, {
            "missing_inputs": [],
            "inputs_used": {
                "notified_sum_insured_per_hectare": inputs.notified_sum_insured_per_hectare,
                "insured_area_hectares": inputs.insured_area_hectares,
            },
        }, inputs.sum_insured_verified and inputs.insured_area_verified

    @staticmethod
    def _calculate(
        inputs: AssessmentInput, sum_insured: Decimal
    ) -> tuple[dict[str, Any], Decimal]:
        if inputs.loss_type == "yield_based":
            threshold_yield = Decimal(str(inputs.threshold_yield))
            actual_yield = Decimal(str(inputs.actual_yield))
            raw_shortfall = threshold_yield - actual_yield
            raw_ratio = raw_shortfall / threshold_yield
            raw_amount = raw_ratio * sum_insured
            yield_shortfall = max(raw_shortfall, Decimal("0"))
            shortfall_ratio = max(raw_ratio, Decimal("0"))
            amount = max(raw_amount, Decimal("0"))
            return {
                "formula": "((threshold_yield - actual_yield) / threshold_yield) * sum_insured",
                "threshold_yield": float(threshold_yield),
                "actual_yield": float(actual_yield),
                "yield_shortfall": float(yield_shortfall),
                "shortfall_ratio": float(shortfall_ratio),
                "sum_insured": float(sum_insured),
                "amount_before_zero_floor": float(raw_amount),
                "negative_claim_floor_applied": raw_amount < 0,
            }, amount

        if inputs.loss_type == "prevented_sowing":
            amount = sum_insured * Decimal("0.25")
            return {
                "formula": "sum_insured * 0.25",
                "sum_insured": float(sum_insured),
                "benefit_rate": 0.25,
            }, amount

        if inputs.loss_type == "localized_calamity":
            affected_area = Decimal(str(inputs.affected_area_percentage))
            crop_loss = Decimal(str(inputs.crop_loss_percentage))
            amount = sum_insured * affected_area * crop_loss
            return {
                "formula": "sum_insured * affected_area_percentage * crop_loss_percentage",
                "sum_insured": float(sum_insured),
                "affected_area_percentage": float(affected_area),
                "crop_loss_percentage": float(crop_loss),
            }, amount

        residual_sum_insured = sum_insured
        crop_loss = Decimal(str(inputs.crop_loss_percentage))
        amount = residual_sum_insured * crop_loss
        return {
            "formula": "available_sum_insured * crop_loss_percentage",
            "available_sum_insured": float(residual_sum_insured),
            "crop_loss_percentage": float(crop_loss),
        }, amount

    @staticmethod
    def _verification_assumptions(inputs: AssessmentInput, sum_insured_verified: bool) -> list[str]:
        assumptions = []
        if not inputs.policy_verified:
            assumptions.append("Applicable policy notification and policy values are not verified.")
        if not inputs.policy_enrollment_verified:
            assumptions.append("Policy enrollment is confirmed but not verified against an authoritative record.")
        if not inputs.premium_status_verified:
            assumptions.append("Premium payment status is confirmed but not verified against an authoritative record.")
        if not sum_insured_verified:
            assumptions.append("Sum Insured or available Sum Insured is user-supplied and not verified.")

        if inputs.loss_type == "yield_based" and not inputs.official_yield_verified:
            assumptions.append("Threshold Yield and Actual Yield are not verified against official CCE/YES-TECH/NCIP data.")
        if inputs.loss_type in {"prevented_sowing", "localized_calamity", "post_harvest_loss"}:
            if not inputs.notification_verified:
                assumptions.append("Applicable add-on notification is not verified against an authoritative State/UT notification.")
            if inputs.eligibility_confirmed is True and not inputs.policy_verified:
                assumptions.append("Add-on eligibility is user-confirmed but not independently verified.")
        if inputs.loss_type in {"localized_calamity", "post_harvest_loss"} and not inputs.loss_assessment_verified:
            assumptions.append("Loss percentage is user-supplied and not verified by the required loss assessment.")
        if inputs.loss_type == "prevented_sowing" and inputs.affected_area_eligible is True and not inputs.policy_verified:
            assumptions.append("Affected-area eligibility is user-confirmed but not verified from official area data.")
        if inputs.loss_type == "post_harvest_loss" and inputs.harvest_timing_eligible is True and not inputs.policy_verified:
            assumptions.append("Harvest timing eligibility is user-confirmed but not independently verified.")
        return assumptions

    @staticmethod
    def _fits_numeric_response(amount: Decimal) -> bool:
        try:
            return math.isfinite(float(amount))
        except OverflowError:
            return False

    @staticmethod
    def _provided_context(inputs: AssessmentInput) -> dict[str, Any]:
        fields = (
            "state",
            "district",
            "insurance_unit",
            "crop",
            "crop_year",
            "season",
            "loss_type",
            "peril",
            "event_date",
            "insured_area_hectares",
            "notified_sum_insured_per_hectare",
            "indemnity_level",
            "threshold_yield",
            "actual_yield",
            "affected_area_percentage",
            "crop_loss_percentage",
            "prior_claim_amount",
            "available_sum_insured",
            "policy_verified",
            "policy_enrollment_confirmed",
            "policy_enrollment_verified",
            "premium_paid_before_peril",
            "premium_status_verified",
            "insured_area_verified",
            "sum_insured_verified",
            "available_sum_insured_verified",
            "official_yield_verified",
            "notification_verified",
            "notification_applicable",
            "eligibility_confirmed",
            "affected_area_eligible",
            "harvest_timing_eligible",
            "loss_assessment_verified",
            "user_assumptions",
        )
        return {
            name: getattr(inputs, name)
            for name in fields
            if getattr(inputs, name) is not None
        }