from fastapi import APIRouter

from app.schemas.requests import PredictionRequest
from app.schemas.responses import PredictionResponse
from app.services.risk_engine import get_risk_engine

router = APIRouter()


@router.post("/predict", response_model=PredictionResponse)
def predict(request: PredictionRequest) -> PredictionResponse:
    result = get_risk_engine().predict(request.features)
    return PredictionResponse(**result)