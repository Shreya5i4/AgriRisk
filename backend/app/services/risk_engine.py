from functools import lru_cache
from typing import Any

from app.core.config import get_settings
from app.llm.llm_service import GroqLLMService
from app.ml.predictor import Predictor
from app.rag.retriever import DocumentRetriever
from app.services.errors import AppServiceError


class RiskEngine:
    """Coordinate independent model and evidence services for API use cases."""

    def __init__(self) -> None:
        self.predictor = Predictor()
        self.retriever = DocumentRetriever()
        self.llm = GroqLLMService()

    def predict(self, features: dict[str, str | int | float]) -> dict[str, Any]:
        return self.predictor.predict(features)

    def retrieve(self, query: str, top_k: int) -> list[dict[str, Any]]:
        return self.retriever.retrieve(query, top_k)

    def recommend(
        self,
        *,
        question: str,
        context: dict[str, Any] | None,
        top_k: int,
    ) -> dict[str, Any]:
        chunks = self.retriever.retrieve(question, top_k)
        if not chunks:
            raise AppServiceError(
                "No relevant document passages were found; a recommendation cannot be grounded.",
                code="evidence_not_found",
            )
        answer = self.llm.generate_recommendation(question, chunks, context)
        sources = [
            {
                "source": str(chunk.get("source", "unknown")),
                "page": int(chunk.get("page", 0)),
                "content": str(chunk.get("text", "")),
                "score": float(chunk.get("score", 0.0)),
            }
            for chunk in chunks
        ]
        return {"answer": answer, "sources": sources}


@lru_cache(maxsize=1)
def get_risk_engine() -> RiskEngine:
    # Construct services lazily on first request, not while importing the API app.
    get_settings()
    return RiskEngine()
