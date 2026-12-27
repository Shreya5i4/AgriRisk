from fastapi import APIRouter

from app.schemas.assessment import AssessmentInput, AssessmentResponse
from app.services.assessment_engine import AssessmentEngine


router = APIRouter()


@router.post("/assessment", response_model=AssessmentResponse)
def assess(request: AssessmentInput) -> AssessmentResponse:
    return AssessmentEngine().assess(request)