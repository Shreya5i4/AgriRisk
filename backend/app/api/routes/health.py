from fastapi import APIRouter

from app.schemas.responses import HealthResponse

router = APIRouter()


@router.get("/health")
def health_check() -> HealthResponse:
    return HealthResponse(status="ok", service="agririsk-api")