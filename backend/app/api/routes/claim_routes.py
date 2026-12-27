from typing import Any, Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field, field_validator

from app.schemas.assessment import AssessmentInput
from app.services.assessment_engine import AssessmentEngine
from app.services.claims_store import get_claims_store
from app.services.errors import AppServiceError
from app.services.risk_engine import get_risk_engine
from weather.claim_weather import get_claim_weather_context

router = APIRouter()


class ClaimSubmission(BaseModel):
    assessment: AssessmentInput
    agricultural_context: dict[str, Any] | None = None
    weather_context: dict[str, Any] | None = None


class ClaimDecision(BaseModel):
    status: Literal["accepted", "rejected"]
    message: str = Field(min_length=12, max_length=1500)

    @field_validator("message")
    @classmethod
    def message_must_include_a_reason(cls, value: str) -> str:
        if len(value.strip()) < 12:
            raise ValueError("Enter a decision reason of at least 12 non-space characters.")
        return value.strip()


@router.post("/claims", status_code=201)
def submit_claim(payload: ClaimSubmission, request: Request):
    result = AssessmentEngine().assess(payload.assessment)
    return get_claims_store().create(
        user=request.state.user,
        inputs=payload.assessment.model_dump(mode="json"),
        result=result.model_dump(mode="json"),
        agricultural_context=payload.agricultural_context,
        weather_context=payload.weather_context,
    )


@router.get("/claims")
def my_claims(request: Request):
    return {"claims": get_claims_store().list_for_user(request.state.user["id"])}


@router.get("/admin/claims")
def admin_claims():
    return {"claims": get_claims_store().list_all()}


@router.get("/admin/claims/{claim_id}")
def admin_claim_detail(claim_id: int):
    return get_claims_store().get(claim_id)


@router.post("/admin/claims/{claim_id}/report")
def generate_report(claim_id: int, refresh: bool = False):
    store = get_claims_store()
    claim = store.get(claim_id)
    if refresh and claim["status"] != "submitted":
        raise AppServiceError("A final claim decision has already been recorded; its report cannot be regenerated.", status_code=409, code="claim_already_decided")
    if claim["report"] and not refresh:
        return claim
    inputs = claim["assessment_inputs"]
    weather_context = get_claim_weather_context(inputs)
    claim = store.save_weather_context(claim_id, weather_context)
    question = (
        f"Review this PMFBY {inputs.get('loss_type', '').replace('_', ' ')} claim. Explain policy eligibility checks and required evidence, "
        "identify missing or unverified information, and explain the assessment calculation. Summarize any weather observations with their place and date range. "
        "Do not decide the claim or infer that weather proves loss."
    )
    context = {
        "claim_id": claim_id,
        "claimant_submitted_inputs": inputs,
        "deterministic_assessment": claim["assessment_result"],
        "agricultural_context": claim["agricultural_context"],
        "weather_context": weather_context,
        "instruction": "Weather/APY are contextual only and do not verify eligibility, policy enrollment, or physical loss. Admin makes the decision.",
    }
    report = get_risk_engine().recommend(question=question, context=context, top_k=5)
    return store.save_report(claim_id, report)


@router.post("/admin/claims/{claim_id}/decision")
def decide_claim(claim_id: int, payload: ClaimDecision, request: Request):
    return get_claims_store().decide(claim_id, payload.status, payload.message, request.state.user["id"])
