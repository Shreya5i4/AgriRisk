from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    service: str


class PredictionResponse(BaseModel):
    prediction: float
    target: str


class RetrievedSource(BaseModel):
    source: str
    page: int
    content: str
    score: float


class RetrievalResponse(BaseModel):
    query: str
    results: list[RetrievedSource]


class RecommendationResponse(BaseModel):
    answer: str
    sources: list[RetrievedSource]