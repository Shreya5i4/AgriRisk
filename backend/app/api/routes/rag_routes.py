from fastapi import APIRouter

from app.schemas.requests import RetrievalRequest
from app.schemas.responses import RetrievalResponse
from app.services.risk_engine import get_risk_engine

router = APIRouter()


@router.post("/rag/search", response_model=RetrievalResponse)
def search_documents(request: RetrievalRequest) -> RetrievalResponse:
    results = get_risk_engine().retrieve(request.query, request.top_k)
    return RetrievalResponse(query=request.query, results=results)