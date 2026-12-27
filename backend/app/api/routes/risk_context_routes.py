from fastapi import APIRouter

from app.schemas.risk_context import AgriculturalRiskContext, RiskContextRequest
from app.services.risk_context_service import AgriculturalRiskContextService


router = APIRouter()


@router.post("/risk-context", response_model=AgriculturalRiskContext)
def get_risk_context(request: RiskContextRequest) -> AgriculturalRiskContext:
    return AgriculturalRiskContextService().get_context(request)