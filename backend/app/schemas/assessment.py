from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


AssessmentType = Literal[
    "yield_based",
    "prevented_sowing",
    "localized_calamity",
    "post_harvest_loss",
]
AssessmentStatus = Literal["illustrative", "verified", "insufficient_verified_inputs"]


class AssessmentInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    state: str | None = None
    district: str | None = None
    insurance_unit: str | None = None
    crop: str | None = None
    crop_year: int | None = Field(default=None, gt=0)
    season: str | None = None
    loss_type: AssessmentType
    peril: str | None = None
    event_date: date | None = None
    incident_description: str | None = Field(default=None, max_length=1200)

    insured_area_hectares: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    notified_sum_insured_per_hectare: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    indemnity_level: float | None = Field(default=None, ge=0, le=1, allow_inf_nan=False)
    threshold_yield: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    actual_yield: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    affected_area_percentage: float | None = Field(
        default=None,
        ge=0,
        le=1,
        allow_inf_nan=False,
        description="Fraction from 0 to 1; for example, 0.25 represents 25%.",
    )
    crop_loss_percentage: float | None = Field(
        default=None,
        ge=0,
        le=1,
        allow_inf_nan=False,
        description="Fraction from 0 to 1; for example, 0.25 represents 25%.",
    )
    prior_claim_amount: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    available_sum_insured: float | None = Field(default=None, ge=0, allow_inf_nan=False)

    policy_verified: bool = False
    policy_enrollment_confirmed: bool | None = None
    policy_enrollment_verified: bool = False
    premium_paid_before_peril: bool | None = None
    premium_status_verified: bool = False
    insured_area_verified: bool = False
    sum_insured_verified: bool = False
    available_sum_insured_verified: bool = False
    official_yield_verified: bool = False
    notification_verified: bool = False
    notification_applicable: bool | None = None
    eligibility_confirmed: bool | None = None
    affected_area_eligible: bool | None = None
    harvest_timing_eligible: bool | None = None
    loss_assessment_verified: bool = False
    user_assumptions: list[str] = Field(default_factory=list)


class PolicyReference(BaseModel):
    source: str
    page: int = Field(gt=0)
    chunk_id: str
    rule: str


class AssessmentResponse(BaseModel):
    status: AssessmentStatus
    assessment_type: AssessmentType
    estimated_amount_inr: float | None
    currency: Literal["INR"] = "INR"
    calculation: dict[str, Any]
    inputs_used: dict[str, Any]
    missing_inputs: list[str]
    blocking_reasons: list[str] = Field(default_factory=list)
    assumptions: list[str]
    policy_basis: list[PolicyReference]
