from fastapi import APIRouter

from app.schemas.requests import RecommendationRequest
from app.schemas.responses import RecommendationResponse
from app.services.risk_engine import get_risk_engine

router = APIRouter()


@router.post("/recommendations", response_model=RecommendationResponse)
def recommend(request: RecommendationRequest) -> RecommendationResponse:
    result = get_risk_engine().recommend(
        question=request.question,
        context=request.context,
        top_k=request.top_k,
    )
    return RecommendationResponse(**result)