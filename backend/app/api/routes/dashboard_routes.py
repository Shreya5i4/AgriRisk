from fastapi import APIRouter

from app.core.config import get_settings
from app.schemas.auth import CapabilityStatus, DashboardStatus


router = APIRouter()


@router.get("/dashboard/status", response_model=DashboardStatus)
def dashboard_status() -> DashboardStatus:
    settings = get_settings()
    index_ready = (
        (settings.vector_index_path / "index.faiss").is_file()
        and (settings.vector_index_path / "chunks.json").is_file()
    )
    llm_key = settings.groq_api_key.get_secret_value().strip() if settings.groq_api_key else ""
    capabilities = [
        CapabilityStatus(
            name="Claim assessment",
            status="ready",
            detail="Rules-based estimate from the submitted values and verification flags.",
        ),
        CapabilityStatus(
            name="APY crop history",
            status="ready" if settings.apy_dataset_path.is_file() else "needs setup",
            detail="Historical production and yield context from the local APY dataset.",
        ),
        CapabilityStatus(
            name="ML production context",
            status="ready" if settings.model_artifact_path.is_file() else "needs setup",
            detail="Estimates crop production; it is not an insurance-risk or claim prediction.",
        ),
        CapabilityStatus(
            name="Hybrid policy retrieval",
            status="ready" if index_ready else "needs setup",
            detail="Semantic and keyword search over indexed PMFBY source documents.",
        ),
        CapabilityStatus(
            name="LLM policy guidance",
            status="ready" if llm_key else "needs setup",
            detail="Groq explanation grounded in retrieved policy passages; requires GROQ_API_KEY on the backend.",
        ),
        CapabilityStatus(
            name="Weather context",
            status="ready",
            detail="NASA POWER historical summaries resolved from a place and state you provide.",
        ),
    ]
    return DashboardStatus(capabilities=capabilities)
